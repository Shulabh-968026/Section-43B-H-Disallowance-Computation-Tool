import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Plus, Loader2, Building2, FolderOpen } from "lucide-react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import AppShell from "@/components/AppShell";
import {
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription, DialogTrigger, DialogFooter,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";

export default function ClientsPage() {
  const [clients, setClients] = useState([]);
  const [loading, setLoading] = useState(true);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ name: "", file_no: "", client_type: "Single" });
  const [busy, setBusy] = useState(false);

  const refresh = async () => {
    try {
      const { data } = await api.get("/clients");
      setClients(data);
    } catch {
      toast.error("Failed to load clients");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { refresh(); }, []);

  const create = async () => {
    if (!form.name.trim()) { toast.error("Name required"); return; }
    setBusy(true);
    try {
      await api.post("/clients", form);
      toast.success("Client added");
      setOpen(false);
      setForm({ name: "", file_no: "", client_type: "Single" });
      refresh();
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <AppShell>
      <main className="flex-1 px-4 md:px-10 py-8 max-w-[1400px] w-full">
        <div className="flex items-end justify-between gap-3 mb-2">
          <div>
            <div className="section-label mb-2">Workspace</div>
            <h1 className="font-display text-3xl md:text-4xl font-semibold tracking-tight text-gray-900">
              All Clients
            </h1>
            <p className="text-sm text-gray-600 mt-2">
              Pick a client file to access their audit utilities.
            </p>
          </div>
          <Dialog open={open} onOpenChange={setOpen}>
            <DialogTrigger asChild>
              <button className="btn-primary-swiss flex items-center gap-2" data-testid="add-client-btn">
                <Plus size={14} /> Add Client
              </button>
            </DialogTrigger>
            <DialogContent className="rounded-sm">
              <DialogHeader>
                <DialogTitle className="font-display">New Client File</DialogTitle>
                <DialogDescription className="text-xs text-gray-500">
                  Add a new client to your audit workspace.
                </DialogDescription>
              </DialogHeader>
              <div className="space-y-4 py-2">
                <div>
                  <Label className="text-xs uppercase tracking-wider text-gray-500">Client Name</Label>
                  <Input
                    value={form.name}
                    onChange={(e) => setForm({ ...form, name: e.target.value })}
                    placeholder="ABC Pvt Ltd"
                    className="rounded-sm mt-1"
                    data-testid="new-client-name"
                  />
                </div>
                <div>
                  <Label className="text-xs uppercase tracking-wider text-gray-500">File No</Label>
                  <Input
                    value={form.file_no}
                    onChange={(e) => setForm({ ...form, file_no: e.target.value })}
                    placeholder="A-505"
                    className="rounded-sm mt-1 font-mono"
                    data-testid="new-client-file"
                  />
                </div>
                <div>
                  <Label className="text-xs uppercase tracking-wider text-gray-500">Type</Label>
                  <Select
                    value={form.client_type}
                    onValueChange={(v) => setForm({ ...form, client_type: v })}
                  >
                    <SelectTrigger className="rounded-sm mt-1" data-testid="new-client-type">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="Single">Single</SelectItem>
                      <SelectItem value="Group">Group</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </div>
              <DialogFooter>
                <button onClick={create} disabled={busy} className="btn-primary-swiss flex items-center gap-2" data-testid="confirm-add-client">
                  {busy ? <Loader2 className="animate-spin" size={14} /> : <Plus size={14} />}
                  Create
                </button>
              </DialogFooter>
            </DialogContent>
          </Dialog>
        </div>

        <div className="text-xs text-gray-500 font-mono mb-6" data-testid="client-count">
          {loading ? "Loading…" : `${clients.length} client${clients.length === 1 ? "" : "s"}`}
        </div>

        {loading ? (
          <div className="flex items-center gap-2 text-gray-500"><Loader2 className="animate-spin" size={14} /> Loading…</div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {clients.map((c) => (
              <Link
                key={c.id}
                to={`/clients/${c.id}`}
                className="swiss-card p-5 group block"
                data-testid={`client-card-${c.id}`}
              >
                <div className="flex items-start justify-between gap-2 mb-6">
                  <div className="h-10 w-10 rounded-sm border border-gray-200 flex items-center justify-center text-gray-700 group-hover:border-gray-900 group-hover:text-gray-900">
                    <Building2 size={18} />
                  </div>
                  <span className="text-[10px] uppercase tracking-wider px-2 py-1 border border-gray-200 rounded-sm text-gray-700 bg-gray-50 font-semibold">
                    {c.client_type || "Single"}
                  </span>
                </div>
                <div className="font-display text-lg font-semibold text-gray-900 group-hover:underline underline-offset-4 decoration-2">
                  {c.name}
                </div>
                <div className="mt-1 text-xs text-gray-500 font-mono">
                  FILE · {c.file_no || "—"}
                </div>
                <div className="mt-6 flex items-center gap-2 text-xs text-gray-700 group-hover:text-gray-900">
                  <FolderOpen size={13} />
                  <span>Open utilities →</span>
                </div>
              </Link>
            ))}
          </div>
        )}
      </main>
    </AppShell>
  );
}
