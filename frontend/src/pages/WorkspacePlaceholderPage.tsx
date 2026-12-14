import { Badge, Card } from "@/components/ui/Card";

interface WorkspacePlaceholderPageProps {
  title: string;
  phase: string;
  description: string;
}

export function WorkspacePlaceholderPage({
  title,
  phase,
  description,
}: WorkspacePlaceholderPageProps) {
  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <Card className="p-6 space-y-3">
        <div className="flex items-center justify-between">
          <h1 className="text-xl font-bold tracking-tight">{title}</h1>
          <Badge>{phase}</Badge>
        </div>
        <p className="text-sm text-muted-foreground leading-relaxed">
          {description}
        </p>
      </Card>
    </div>
  );
}
