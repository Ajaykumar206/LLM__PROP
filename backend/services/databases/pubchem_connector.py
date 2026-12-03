from typing import Dict, Any, Optional
import httpx
from backend.utils.logging_config import logger


class PubChemConnector:
    """Resolves chemical compound names to formulas and retrieves PubChem metadata when relevant."""

    BASE_URL = "https://pubchem.ncbi.nlm.nih.gov/rest/pug"

    def resolve_name(self, name: str) -> Optional[Dict[str, Any]]:
        clean = (name or "").strip()
        if not clean or len(clean) < 2:
            return None
        try:
            with httpx.Client(timeout=6.0) as client:
                resp = client.get(
                    f"{self.BASE_URL}/compound/name/{httpx.URL(clean).raw_path.decode() if False else clean}/property/MolecularFormula,MolecularWeight,IUPACName,Title/JSON"
                )
                if resp.status_code == 200:
                    props = resp.json().get("PropertyTable", {}).get("Properties", [])
                    if props:
                        p = props[0]
                        return {
                            "cid": p.get("CID"),
                            "formula": p.get("MolecularFormula"),
                            "molecular_weight": p.get("MolecularWeight"),
                            "iupac_name": p.get("IUPACName"),
                            "title": p.get("Title"),
                            "source_database": "PubChem (PUG REST)",
                        }
        except Exception as e:
            logger.debug(f"PubChem lookup skipped/failed for {clean}: {e}")
        return None


pubchem_connector = PubChemConnector()
