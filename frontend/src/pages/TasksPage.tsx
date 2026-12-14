import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { CheckCircle2, Circle, Plus, Trash2 } from "lucide-react";
import { tasksApi } from "@/services/api";
import { Button } from "@/components/ui/Button";
import { Badge, Card, Input } from "@/components/ui/Card";

export function TasksPage() {
  const queryClient = useQueryClient();
  const [statusFilter, setStatusFilter] = useState("");
  const [title, setTitle] = useState("");
  const [priority, setPriority] = useState<"low" | "medium" | "high">("medium");

  const { data: tasks = [], isLoading } = useQuery({
    queryKey: ["tasks", statusFilter],
    queryFn: () => tasksApi.list({ status: statusFilter || undefined }),
  });

  const createMutation = useMutation({
    mutationFn: () => tasksApi.create({ title: title.trim(), priority }),
    onSuccess: () => {
      setTitle("");
      queryClient.invalidateQueries({ queryKey: ["tasks"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
    },
  });

  const toggleMutation = useMutation({
    mutationFn: ({ id, nextStatus }: { id: string; nextStatus: "pending" | "completed" }) =>
      tasksApi.update(id, { status: nextStatus }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["tasks"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: tasksApi.delete,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["tasks"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
    },
  });

  const handleAdd = (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim()) return;
    createMutation.mutate();
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Tasks</h1>
          <p className="text-sm text-muted-foreground">
            Action items extracted from meeting/project notes and manual to-dos.
          </p>
        </div>

        <select
          aria-label="Filter tasks by status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="h-9 rounded-lg border border-input bg-background px-3 text-sm"
        >
          <option value="">All Statuses</option>
          <option value="pending">Pending</option>
          <option value="completed">Completed</option>
        </select>
      </div>

      <Card className="p-4">
        <form onSubmit={handleAdd} className="flex flex-wrap gap-2">
          <Input
            className="flex-1 min-w-[200px]"
            placeholder="Add a task..."
            value={title}
            onChange={(e) => setTitle(e.target.value)}
          />
          <select
            aria-label="Task priority"
            value={priority}
            onChange={(e) =>
              setPriority(e.target.value as "low" | "medium" | "high")
            }
            className="h-9 rounded-lg border border-input bg-background px-3 text-sm"
          >
            <option value="low">Low</option>
            <option value="medium">Medium</option>
            <option value="high">High</option>
          </select>
          <Button type="submit" disabled={createMutation.isPending}>
            <Plus className="h-4 w-4" />
            Add Task
          </Button>
        </form>
      </Card>

      <Card className="divide-y divide-border">
        {isLoading ? (
          <p className="p-4 text-sm text-muted-foreground">Loading tasks...</p>
        ) : tasks.length === 0 ? (
          <p className="p-6 text-center text-sm text-muted-foreground">
            No tasks yet. Enhance a meeting/project note or add a task above.
          </p>
        ) : (
          tasks.map((task) => {
            const done = task.status === "completed";
            return (
              <div
                key={task.id}
                className="flex items-center justify-between gap-3 p-4"
              >
                <div className="flex items-start gap-3">
                  <button
                    type="button"
                    aria-label="Toggle task completion"
                    onClick={() =>
                      toggleMutation.mutate({
                        id: task.id,
                        nextStatus: done ? "pending" : "completed",
                      })
                    }
                    className="mt-0.5 text-primary"
                  >
                    {done ? (
                      <CheckCircle2 className="h-5 w-5 text-emerald-500" />
                    ) : (
                      <Circle className="h-5 w-5 text-muted-foreground" />
                    )}
                  </button>
                  <div>
                    <p
                      className={`text-sm font-medium ${
                        done ? "line-through text-muted-foreground" : ""
                      }`}
                    >
                      {task.title}
                    </p>
                    <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                      <Badge className="capitalize">{task.priority}</Badge>
                      {task.assignee && <span>Owner: {task.assignee}</span>}
                      {task.due_date && (
                        <span>
                          Due: {new Date(task.due_date).toLocaleDateString()}
                        </span>
                      )}
                      {task.note_id && (
                        <Link
                          to={`/notes?id=${task.note_id}`}
                          className="text-primary hover:underline"
                        >
                          Source Note
                        </Link>
                      )}
                    </div>
                  </div>
                </div>

                <Button
                  variant="ghost"
                  size="icon"
                  aria-label="Delete task"
                  onClick={() => deleteMutation.mutate(task.id)}
                >
                  <Trash2 className="h-4 w-4 text-red-500" />
                </Button>
              </div>
            );
          })
        )}
      </Card>
    </div>
  );
}
