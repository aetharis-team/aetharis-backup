import type { HTMLAttributes } from "react";
import { BlockMath, InlineMath } from "react-katex";
import "katex/dist/katex.min.css";

interface FormulaDisplayProps extends HTMLAttributes<HTMLDivElement> {
  latex: string;
  inline?: boolean;
}

export default function FormulaDisplay({
  latex,
  inline = false,
  className = "",
  ...props
}: FormulaDisplayProps) {
  return (
    <div className={`font-data ${className}`} {...props}>
      {inline ? <InlineMath math={latex} /> : <BlockMath math={latex} />}
    </div>
  );
}
