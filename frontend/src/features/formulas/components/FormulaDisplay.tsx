import { useEffect, useRef, useState, type HTMLAttributes } from "react";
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
  const ref = useRef<HTMLDivElement>(null);
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry!.isIntersecting) {
          setVisible(true);
          observer.disconnect();
        }
      },
      { rootMargin: "200px" },
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  return (
    <div ref={ref} className={`font-data ${className}`} {...props}>
      {visible ? (
        inline ? <InlineMath math={latex} /> : <BlockMath math={latex} />
      ) : (
        <div className="h-6" aria-hidden />
      )}
    </div>
  );
}
