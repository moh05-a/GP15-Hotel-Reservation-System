import React, { useEffect, useRef } from "react";
import { CircleCheck, TriangleAlert, CircleX } from "lucide-react";

export function Feedback({ tone = "success", children }) {
  const ref = useRef(null);
  useEffect(() => {
    if (children) ref.current?.scrollIntoView({ block: "nearest" });
  }, [children]);
  if (!children) return null;
  const Icon = { success: CircleCheck, warning: TriangleAlert, error: CircleX }[
    tone
  ];
  return (
    <div
      className={"notice " + tone}
      ref={ref}
      role={tone === "success" ? "status" : "alert"}
    >
      <Icon />
      <span>{children}</span>
    </div>
  );
}
