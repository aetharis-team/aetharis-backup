interface ModuleSectionHeadingProps {
  name: string;
}

export default function ModuleSectionHeading({ name }: ModuleSectionHeadingProps) {
  return (
    <h3 className="font-display text-sm font-semibold uppercase tracking-wider text-stellar">
      {name.replace(/_/g, " ")}
    </h3>
  );
}
