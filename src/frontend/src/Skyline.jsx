import React from "react";
// A small illustrated hillside. Deterministic geometry keeps the skyline stable on refresh.
export default function Skyline() {
  const house = (x, y, w, h, t, i) => (
    <g key={i} transform={"translate(" + x + "," + y + ")"}>
      <path fill={t[1]} d={`M0 0h${w}v${h}H0z`} />
      <path fill={t[0]} d={`M0 0h${w * 0.68}v${h}H0z`} />
      <path d={`M-2 0h${w + 4}`} stroke={t[2]} strokeWidth="3" />
      <rect x="4" y="-8" width={w * 0.34} height="8" fill={t[0]} />
      {Array.from({ length: Math.floor(h / 18) }, (_, j) =>
        [0.14, 0.4, 0.76].map((v, k) => (
          <rect
            key={j + "-" + k}
            x={w * v}
            y={7 + 18 * j}
            width={w * 0.11}
            height="9"
            rx={k === 0 ? 3 : 0}
            fill={t[2]}
          />
        )),
      )}
    </g>
  );
  const layers = [
    ["#f1cc9c", "#e9b187", "#c58c6a"],
    ["#dfa378", "#c87e5e", "#975f4e"],
    ["#b76547", "#9f5338", "#553f38"],
  ];
  return (
    <svg
      className="sky"
      viewBox="0 0 700 300"
      preserveAspectRatio="xMaxYMax meet"
      aria-hidden="true"
    >
      <circle cx="449" cy="114" r="77" fill="#edaa55" />
      <path d="M0 243 Q170 74 315 157T700 93V300H0" fill="#f0d1af" />
      <path d="M32 299 Q165 143 290 190T700 120V300" fill="#e8b386" />
      {layers.map((colors, l) => (
        <g key={l}>
          {Array.from({ length: 15 }, (_, i) => {
            let x = 15 + i * 50 + l * 10,
              y =
                215 +
                l * 45 -
                i * 6 +
                30 * Math.sin(i * 0.74 + 3 * l) -
                ((i * 7) % 25);
            return house(x, y, 52, 320 - y, colors, i);
          })}
        </g>
      ))}
      <g fill="#f7dfb2">
        <path d="M492 145a41 41 0 0 1 82 0v101h-82z" />
        <path d="M484 145h98v100h-98z" />
        <path d="M602 241V70l9-37 9 37v171z" />
        <path d="M596 88h30v7h-30z" />
      </g>
      {[493, 518, 543, 568, 603].map((x) => (
        <path key={x} fill="#8a4e37" d={`M${x} 207v-35a6 6 0 0 1 12 0v35z`} />
      ))}
      <path d="M122 300Q240 217 362 263T700 195V300" fill="#4e6653" />
      {[172, 210, 378, 433, 565, 657, 684].map((x, i) => (
        <ellipse
          key={x}
          fill={i % 2 ? "#253f36" : "#314e41"}
          cx={x}
          cy={279 - (i % 3) * 18}
          rx="12"
          ry={69 + (i % 4) * 13}
        />
      ))}
      <path d="M0 300Q157 269 290 295T700 234V300" fill="#1c4137" />
      <path
        d="M260 74q10-2 15 7 6-12 17-11m13-15q8-2 13 5 7-10 14-9m-9 44q7-2 12 4 4-8 12-8"
        fill="none"
        stroke="#6b624d"
        strokeWidth="2"
      />
    </svg>
  );
}
