import React, { useEffect, useRef } from 'react';
import Plotly from 'plotly.js-dist-min';

interface PlotlyChartProps {
  data: any[];
  layout?: Record<string, any>;
  className?: string;
  height?: number;
  darkMode?: boolean;
}

export const PlotlyChart: React.FC<PlotlyChartProps> = ({
  data,
  layout = {},
  className = '',
  height = 300,
  darkMode = true,
}) => {
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    const textColor = darkMode ? '#cbd5e1' : '#334155';
    const gridColor = darkMode ? 'rgba(148, 163, 184, 0.14)' : 'rgba(15, 23, 42, 0.1)';

    const mergedLayout = {
      autosize: true,
      height,
      margin: { l: 50, r: 20, t: 36, b: 44 },
      paper_bgcolor: 'rgba(0,0,0,0)',
      plot_bgcolor: 'rgba(0,0,0,0)',
      font: { family: 'Inter, system-ui, sans-serif', color: textColor, size: 11 },
      xaxis: { gridcolor: gridColor, zerolinecolor: gridColor, ...(layout.xaxis || {}) },
      yaxis: { gridcolor: gridColor, zerolinecolor: gridColor, ...(layout.yaxis || {}) },
      ...layout,
    };

    Plotly.newPlot(el, data, mergedLayout, { responsive: true, displayModeBar: false });

    const onResize = () => {
      if (el) Plotly.Plots.resize(el);
    };
    window.addEventListener('resize', onResize);
    return () => {
      window.removeEventListener('resize', onResize);
      if (el) Plotly.purge(el);
    };
  }, [data, layout, height, darkMode]);

  return <div ref={containerRef} className={`w-full ${className}`} style={{ height }} />;
};
