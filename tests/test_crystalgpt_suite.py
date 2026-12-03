import io
import json
import numpy as np
import pytest
from PIL import Image
from fastapi.testclient import TestClient

from backend.main import app
from backend.services.formula_parser_service import formula_parser_service
from backend.services.crystal_structure_service import crystal_structure_service
from backend.services.image_analysis_service import image_analysis_service
from backend.services.xrd_analysis_service import xrd_analysis_service
from backend.services.report_service import report_service
from ml.featurizer import featurize_composition, get_reduced_formula
from ml.splitters import create_composition_disjoint_splits
import pandas as pd

client = TestClient(app)


def test_formula_parser_general_and_names():
    res1 = formula_parser_service.analyze_formula("Li7La3Zr2O12")
    assert res1 is not None
    assert res1["reduced_formula"] == "Li7La3Zr2O12"
    assert set(res1["elements"]) == {"Li", "La", "Zr", "O"}
    assert abs(sum(e["weight_percent"] for e in res1["elemental_breakdown"]) - 100.0) < 0.2

    res2 = formula_parser_service.analyze_formula("barium titanate")
    assert res2 is not None
    assert res2["reduced_formula"] == "BaTiO3"

    # Nonsense string must be rejected cleanly
    assert formula_parser_service.analyze_formula("NotARealMaterial123!!!") is None


def test_composition_disjoint_splitter_zero_leakage():
    df = pd.DataFrame({
        "reduced_formula": ["TiO2", "TiO2", "SiO2", "SiO2", "GaAs", "GaN", "ZnO", "Al2O3", "MgO", "Fe2O3", "CaCO3", "NaCl", "BaTiO3", "LiFePO4", "CuO", "ZrO2"],
        "val": list(range(16)),
    })
    tr, va, te = create_composition_disjoint_splits(df, group_col="reduced_formula", val_size=0.2, test_size=0.2)
    assert set(tr["reduced_formula"]).isdisjoint(set(va["reduced_formula"]))
    assert set(tr["reduced_formula"]).isdisjoint(set(te["reduced_formula"]))
    assert set(va["reduced_formula"]).isdisjoint(set(te["reduced_formula"]))


def test_featurizer_works_on_unseen_formula():
    vec = featurize_composition("CsPbI3")
    assert vec is not None
    assert np.all(np.isfinite(vec))
    assert get_reduced_formula("Ti2O4") == "TiO2"


def test_opencv_image_preprocessing():
    from PIL import ImageDraw
    # Generate a synthetic 2D periodic lattice image
    x = np.linspace(0, 8 * np.pi, 128)
    xx, yy = np.meshgrid(x, x)
    grid = ((np.sin(xx) + np.sin(yy) + 2.0) / 4.0 * 255).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(grid).save(buf, format="PNG")
    metrics = image_analysis_service.preprocess_with_opencv(buf.getvalue(), "lattice.png")
    assert metrics["width"] == 128
    assert metrics["height"] == 128
    assert metrics["fft_periodicity_ratio"] > 10.0
    assert metrics["crystalline_periodicity_signal"] is True

    # Ruled paper lines (1D periodicity only) must NOT trigger crystalline_periodicity_signal
    ruled = Image.new("L", (256, 512), 235)
    draw_r = ImageDraw.Draw(ruled)
    for ry in range(20, 512, 24):
        draw_r.line([(0, ry), (256, ry)], fill=180, width=2)
    rbuf = io.BytesIO()
    ruled.save(rbuf, format="PNG")
    r_metrics = image_analysis_service.preprocess_with_opencv(rbuf.getvalue(), "ruled.png")
    assert r_metrics["crystalline_periodicity_signal"] is False

    # Local OCR + formula extraction + offline classification
    txt_img = Image.new("RGB", (420, 140), "white")
    draw_t = ImageDraw.Draw(txt_img)
    draw_t.text((24, 48), "Sample: TiO2  Band Gap: 3.2 eV", fill="black")
    tbuf = io.BytesIO()
    txt_img.save(tbuf, format="PNG")
    ocr_res = image_analysis_service._run_local_ocr([{"bytes": tbuf.getvalue(), "mime_type": "image/png", "filename": "note.png"}])
    if ocr_res.get("ocr_available"):
        cands = [c["formula"] for c in ocr_res.get("candidate_formulas", [])]
        assert any("Ti" in c and "O2" in c for c in cands)
    va = image_analysis_service._classify_offline_image([metrics], ocr_res)
    assert va["image_category"] != "Unclassified Scientific Image"


def test_xrd_numerical_peak_detection_and_bragg():
    # Synthetic Si-like peaks around 28.44, 47.30, 56.12 deg
    tt = np.linspace(15, 75, 1200)
    intensity = np.full_like(tt, 10.0)
    for pos, amp in [(28.44, 100.0), (47.30, 55.0), (56.12, 30.0)]:
        intensity += amp * np.exp(-0.5 * ((tt - pos) / 0.25) ** 2)
    csv_bytes = "\n".join(f"{t:.3f},{y:.3f}" for t, y in zip(tt, intensity)).encode("utf-8")
    res = xrd_analysis_service.analyze_numerical_xrd(csv_bytes, "si_synth.csv", candidate_formulas=["Si"])
    assert res["status"] == "success"
    assert res["detected_peaks_count"] >= 3
    top_pos = [p["two_theta_deg"] for p in res["top_peaks"]]
    assert any(abs(p - 28.44) < 0.3 for p in top_pos)
    assert res["top_peaks"][0]["d_spacing_angstrom"] is not None


def test_api_endpoints_comprehensive():
    # Health
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "healthy"

    # Formula parser endpoint
    r = client.get("/api/materials/parse-formula?q=SrTiO3")
    assert r.status_code == 200
    assert r.json()["reduced_formula"] == "SrTiO3"

    # Search existing & unseen formula
    r = client.get("/api/materials/search?q=TiO2&external=false")
    assert r.status_code == 200
    data = r.json()
    assert data["count"] >= 1
    assert data["selected_material"] is not None
    mat_id = data["selected_material"]["material_id"]

    # Structure supercell endpoint
    r_sc = client.get(f"/api/materials/{mat_id}/structure?sx=2&sy=1&sz=1")
    if r_sc.status_code == 200:
        assert r_sc.json()["supercell"] == [2, 1, 1]

    # Compare endpoint
    r_cmp = client.post("/api/materials/compare", json={"queries": ["TiO2", "SiO2"]})
    assert r_cmp.status_code == 200
    assert r_cmp.json()["count"] == 2

    # Conversation lifecycle
    r_conv = client.post("/api/chat/conversations", json={"title": "Pytest Session"})
    assert r_conv.status_code == 200
    cid = r_conv.json()["id"]
    r_get = client.get(f"/api/chat/conversations/{cid}")
    assert r_get.status_code == 200

    # Streaming chat endpoint roundtrip
    with client.stream("POST", "/api/chat/stream", data={"message": "SiO2", "conversation_id": cid}) as r_stream:
        assert r_stream.status_code == 200
        body = "".join(r_stream.iter_text())
        assert '"type": "done"' in body

    r_del = client.delete(f"/api/chat/conversations/{cid}")
    assert r_del.status_code == 200

    # Report export (MD & PDF)
    r_md = client.post("/api/reports/export", json={"material_id_or_formula": mat_id, "format": "md"})
    assert r_md.status_code == 200
    assert "CrystalGPT" in r_md.text

    r_pdf = client.post("/api/reports/export", json={"material_id_or_formula": mat_id, "format": "pdf"})
    assert r_pdf.status_code == 200
    assert r_pdf.content.startswith(b"%PDF")

    # Invalid CIF rejected cleanly
    r_cif = client.post("/api/crystal/analyze-cif", json={"cif_content": "not a cif"})
    assert r_cif.status_code == 400

    # Material showcase endpoint
    r_show = client.get("/api/materials/showcase?limit=6&category=semiconductor")
    assert r_show.status_code == 200
    assert r_show.json()["count"] >= 1

    # Image permanent upload -> gallery -> file serve -> delete roundtrip
    img_buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(213, 165, 74)).save(img_buf, format="PNG")
    img_buf.seek(0)
    r_up = client.post(
        "/api/vision/analyze",
        data={"question": "Identify test pattern"},
        files={"images": ("test_crystal.png", img_buf.getvalue(), "image/png")},
    )
    assert r_up.status_code == 200
    assets = r_up.json().get("stored_assets", [])
    assert len(assets) == 1
    asset_id = assets[0]["id"]

    r_gal = client.get("/api/vision/gallery")
    assert r_gal.status_code == 200
    assert any(item["id"] == asset_id for item in r_gal.json()["items"])

    r_file = client.get(f"/api/vision/assets/{asset_id}/file")
    assert r_file.status_code == 200
    assert r_file.content.startswith(b"\x89PNG")

    r_del_img = client.delete(f"/api/vision/assets/{asset_id}")
    assert r_del_img.status_code == 200

    r_gal2 = client.get("/api/vision/gallery")
    assert not any(item["id"] == asset_id for item in r_gal2.json()["items"])
