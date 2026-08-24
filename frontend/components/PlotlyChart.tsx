"use client";

import React, { useEffect, useState } from "react";

interface PlotlyChartProps {
  data: any[];
  layout?: any;
  style?: React.CSSProperties;
}

export default function PlotlyChart({ data, layout, style }: PlotlyChartProps) {
  const [Plot, setPlot] = useState<any>(null);

  useEffect(() => {
    import("react-plotly.js").then((PlotlyModule) => {
      setPlot(() => PlotlyModule.default);
    });
  }, []);

  if (!Plot) {
    return (
      <div className="w-full h-80 flex items-center justify-center border border-gray-200 bg-slate-50 text-gray-400 font-sans text-sm rounded-xl">
        Loading visualization engine...
      </div>
    );
  }

  return (
    <Plot
      data={data}
      layout={{
        autosize: true,
        margin: { l: 40, r: 40, b: 40, t: 40 },
        paper_bgcolor: "#FFFFFF",
        plot_bgcolor: "#FFFFFF",
        font: { family: "'Zilla Slab', Georgia, serif", color: "#1A202C" },
        ...layout,
      }}
      useResizeHandler
      style={{ width: "100%", height: "100%", minHeight: "350px", ...style }}
    />
  );
}
