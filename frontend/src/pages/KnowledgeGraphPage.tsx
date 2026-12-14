import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import ReactFlow, {
  Background,
  Controls,
  Edge,
  MarkerType,
  MiniMap,
  Node,
} from "reactflow";
import "reactflow/dist/style.css";
import { Check, Network, Search, Sparkles, X } from "lucide-react";
import { graphApi } from "@/services/api";
import { Button } from "@/components/ui/Button";
import { Badge, Card, Input } from "@/components/ui/Card";

export function KnowledgeGraphPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");

  const { data, isLoading } = useQuery({
    queryKey: ["knowledge-graph"],
    queryFn: graphApi.get,
  });

  const suggestMutation = useMutation({
    mutationFn: graphApi.suggest,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["knowledge-graph"] });
    },
  });

  const updateEdgeMutation = useMutation({
    mutationFn: ({
      id,
      approval_status,
      relationship_type,
    }: {
      id: string;
      approval_status?: "approved" | "rejected" | "suggested";
      relationship_type?: string;
    }) => graphApi.updateRelationship(id, { approval_status, relationship_type }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["knowledge-graph"] });
    },
  });

  const filteredNodes = useMemo(() => {
    const items = data?.nodes ?? [];
    if (!search.trim()) return items;
    const q = search.toLowerCase();
    return items.filter(
      (n) =>
        n.title.toLowerCase().includes(q) ||
        n.entities.some((e) => e.toLowerCase().includes(q))
    );
  }, [data?.nodes, search]);

  const rfNodes: Node[] = useMemo(() => {
    const cols = 3;
    return filteredNodes.map((n, idx) => ({
      id: n.id,
      position: {
        x: (idx % cols) * 280 + 40,
        y: Math.floor(idx / cols) * 160 + 40,
      },
      data: {
        label: (
          <div className="text-left">
            <div className="font-semibold text-xs line-clamp-1">{n.title}</div>
            <div className="text-[10px] text-slate-500 capitalize">
              {n.note_type}
            </div>
          </div>
        ),
      },
      style: {
        borderRadius: 12,
        padding: 10,
        width: 220,
        border: "1px solid #6366f1",
        background: "#ffffff",
      },
    }));
  }, [filteredNodes]);

  const visibleIds = useMemo(
    () => new Set(filteredNodes.map((n) => n.id)),
    [filteredNodes]
  );

  const rfEdges: Edge[] = useMemo(() => {
    return (data?.edges ?? [])
      .filter(
        (e) =>
          visibleIds.has(e.source_note_id) && visibleIds.has(e.target_note_id)
      )
      .map((e) => ({
        id: e.id,
        source: e.source_note_id,
        target: e.target_note_id,
        label: `${e.relationship_type.replace("_", " ")} (${Math.round(
          e.confidence * 100
        )}%)`,
        animated: e.approval_status === "suggested",
        style: {
          stroke: e.approval_status === "approved" ? "#10b981" : "#6366f1",
          strokeDasharray: e.approval_status === "suggested" ? "5 5" : undefined,
        },
        markerEnd: { type: MarkerType.ArrowClosed },
      }));
  }, [data?.edges, visibleIds]);

  const suggestedEdges = (data?.edges ?? []).filter(
    (e) => e.approval_status === "suggested"
  );

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
            <Network className="h-5 w-5 text-primary" />
            Knowledge Graph
          </h1>
          <p className="text-sm text-muted-foreground">
            Click any note node to open it. Suggested connections require
            confirmation and include supporting evidence.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <div className="relative w-60">
            <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
            <Input
              className="pl-8"
              placeholder="Search nodes or concepts..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <Button
            onClick={() => suggestMutation.mutate()}
            disabled={suggestMutation.isPending}
          >
            <Sparkles className="h-4 w-4" />
            {suggestMutation.isPending
              ? "Discovering..."
              : "Suggest Connections"}
          </Button>
        </div>
      </div>

      <Card className="h-[460px] overflow-hidden">
        {isLoading ? (
          <div className="flex h-full items-center justify-center text-sm text-muted-foreground">
            Loading knowledge graph...
          </div>
        ) : rfNodes.length === 0 ? (
          <div className="flex h-full items-center justify-center text-sm text-muted-foreground">
            Create at least two notes to explore your knowledge graph.
          </div>
        ) : (
          <ReactFlow
            nodes={rfNodes}
            edges={rfEdges}
            fitView
            onNodeClick={(_, node) => navigate(`/notes?id=${node.id}`)}
          >
            <Background />
            <Controls />
            <MiniMap />
          </ReactFlow>
        )}
      </Card>

      {suggestedEdges.length > 0 && (
        <Card className="p-5 space-y-3">
          <h2 className="text-sm font-semibold">
            Suggested Connections Pending Review ({suggestedEdges.length})
          </h2>
          <div className="space-y-2">
            {suggestedEdges.map((edge) => {
              const srcTitle =
                data?.nodes.find((n) => n.id === edge.source_note_id)?.title ||
                edge.source_note_id;
              const tgtTitle =
                data?.nodes.find((n) => n.id === edge.target_note_id)?.title ||
                edge.target_note_id;
              return (
                <div
                  key={edge.id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border p-3 text-xs"
                >
                  <div className="space-y-1 max-w-2xl">
                    <div className="flex items-center gap-2 font-medium">
                      <span>{srcTitle}</span>
                      <Badge>{edge.relationship_type}</Badge>
                      <span>{tgtTitle}</span>
                    </div>
                    <p className="text-muted-foreground">{edge.evidence}</p>
                  </div>

                  <div className="flex items-center gap-2">
                    <select
                      aria-label="Edit relationship type"
                      value={edge.relationship_type}
                      onChange={(e) =>
                        updateEdgeMutation.mutate({
                          id: edge.id,
                          relationship_type: e.target.value,
                        })
                      }
                      className="h-8 rounded-md border border-input bg-background px-2 text-xs"
                    >
                      {[
                        "related_to",
                        "depends_on",
                        "part_of",
                        "implements",
                        "compared_with",
                        "contradicts",
                      ].map((rt) => (
                        <option key={rt} value={rt}>
                          {rt}
                        </option>
                      ))}
                    </select>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() =>
                        updateEdgeMutation.mutate({
                          id: edge.id,
                          approval_status: "approved",
                        })
                      }
                    >
                      <Check className="h-3.5 w-3.5 text-emerald-500" />
                      Approve
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() =>
                        updateEdgeMutation.mutate({
                          id: edge.id,
                          approval_status: "rejected",
                        })
                      }
                    >
                      <X className="h-3.5 w-3.5 text-red-500" />
                      Reject
                    </Button>
                  </div>
                </div>
              );
            })}
          </div>
        </Card>
      )}
    </div>
  );
}
