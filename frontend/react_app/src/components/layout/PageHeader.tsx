import { Badge } from "@/components/ui/Badge";

export function PageHeader({
  title,
  subtitle,
  badge
}: {
  title: string;
  subtitle: string;
  badge?: string;
}) {
  return (
    <div className="mb-8 flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
      <div>
        {badge ? <Badge variant="blue">{badge}</Badge> : null}
        <h2 className="mt-4 max-w-4xl text-3xl font-black text-[rgb(var(--ink))] md:text-5xl">{title}</h2>
        <p className="mt-3 max-w-3xl text-base leading-7 text-[rgb(var(--muted))]">{subtitle}</p>
      </div>
    </div>
  );
}
