import React, { useEffect, useRef } from 'react';

export function ScannerChart({ points, label, tone = '#c9bcff', minimum, maximum }) {
  const ref = useRef(null);

  useEffect(() => {
    const canvas = ref.current;
    if (!canvas || points.length < 2) return undefined;
    const draw = () => {
      const width = canvas.clientWidth;
      const height = canvas.clientHeight;
      if (!width || !height) return;
      const density = window.devicePixelRatio || 1;
      canvas.width = width * density;
      canvas.height = height * density;
      const ctx = canvas.getContext('2d');
      ctx.scale(density, density);
      const low = minimum ?? Math.min(...points, 0);
      const high = maximum ?? Math.max(...points, 0);
      const range = high - low || 1;
      const horizontalPad = 8;
      const verticalPad = 12;
      const graphHeight = height - verticalPad * 2;
      const y = (value) => verticalPad + (1 - (value - low) / range) * graphHeight;
      ctx.strokeStyle = '#383649';
      ctx.lineWidth = 1;
      for (let step = 0; step < 4; step += 1) {
        const gridBand = verticalPad + graphHeight * step / 3;
        ctx.beginPath();
        ctx.moveTo(horizontalPad, gridBand);
        ctx.lineTo(width - horizontalPad, gridBand);
        ctx.stroke();
      }
      ctx.strokeStyle = tone;
      ctx.lineWidth = 2;
      ctx.lineJoin = 'round';
      ctx.beginPath();
      points.forEach((value, index) => {
        const x = horizontalPad + index * (width - horizontalPad * 2) / (points.length - 1);
        if (index === 0) ctx.moveTo(x, y(value));
        else ctx.lineTo(x, y(value));
      });
      ctx.stroke();
      ctx.fillStyle = tone;
      ctx.beginPath();
      ctx.arc(width - horizontalPad, y(points.at(-1)), 3, 0, 2 * Math.PI);
      ctx.fill();
    };
    const observer = new ResizeObserver(draw);
    observer.observe(canvas);
    draw();
    return () => observer.disconnect();
  }, [points, tone, minimum, maximum]);

  return points.length >= 2 ? <canvas ref={ref} className="scanner-chart" role="img" aria-label={label} /> : null;
}
