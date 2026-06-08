import { Activity } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { formatModelName } from "@/lib/formatters";

export function ModelStatusCard({
  modelVersion,
  description,
  status = "Activo"
}: {
  modelVersion: string;
  description: string;
  status?: string;
}) {
  return (
    <Card>
      <div className="flex items-center justify-between">
        <Badge variant="gold">{formatModelName(modelVersion)}</Badge>
        <Badge variant="green">
          <Activity className="h-3 w-3" />
          {status}
        </Badge>
      </div>
      <h3 className="mt-5 text-2xl font-black text-white">Modelo principal</h3>
      <p className="mt-2 text-sm leading-6 text-slate-400">{description}</p>
    </Card>
  );
}
