import { useState, type FormEvent } from "react"
import { useMutation } from "@tanstack/react-query"
import { toast } from "sonner"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { Button } from "@/components/ui/button"
import { leadsService } from "@/services/leadsService"
import { useInvalidarLeads } from "@/hooks/useInvalidarLeads"

interface CadastroManualModalProps {
  aberto: boolean
  onFechar: () => void
}

const FORM_INICIAL = {
  nome: "",
  categoria: "",
  nicho: "",
  cidade: "",
  origem: "",
  origem_url: "",
  evidencia: "",
}

export function CadastroManualModal({ aberto, onFechar }: CadastroManualModalProps) {
  const [form, setForm] = useState(FORM_INICIAL)
  const [confirmouBusca, setConfirmouBusca] = useState(false)
  const invalidarLeads = useInvalidarLeads()
  const criar = useMutation({
    mutationFn: () => leadsService.criarManual(form),
    onSuccess: () => {
      invalidarLeads()
      toast.success("Lead cadastrado com fonte e evidência.")
      setForm(FORM_INICIAL)
      setConfirmouBusca(false)
      onFechar()
    },
  })

  function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault()
    if (!confirmouBusca) return
    criar.mutate()
  }

  function atualizar(campo: keyof typeof FORM_INICIAL, valor: string) {
    setForm((atual) => ({ ...atual, [campo]: valor }))
  }

  return (
    <Dialog open={aberto} onOpenChange={(open) => !open && onFechar()}>
      <DialogContent className="max-h-[92vh] overflow-y-auto sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>Adicionar oportunidade manualmente</DialogTitle>
          <DialogDescription>
            Cadastre um negócio que você verificou publicamente. A ausência de site fica registrada como observação humana, não como análise automática.
          </DialogDescription>
        </DialogHeader>

        <form onSubmit={enviar} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="manual-nome">Nome do negócio</Label>
              <Input id="manual-nome" required maxLength={200} value={form.nome} onChange={(event) => atualizar("nome", event.target.value)} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="manual-categoria">Segmento</Label>
              <Input id="manual-categoria" maxLength={120} value={form.categoria} onChange={(event) => atualizar("categoria", event.target.value)} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="manual-nicho">Nicho</Label>
              <Input id="manual-nicho" maxLength={100} value={form.nicho} onChange={(event) => atualizar("nicho", event.target.value)} />
            </div>
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="manual-cidade">Cidade ou região</Label>
              <Input id="manual-cidade" required maxLength={120} value={form.cidade} onChange={(event) => atualizar("cidade", event.target.value)} />
            </div>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="manual-origem">Fonte consultada</Label>
            <Input id="manual-origem" required maxLength={120} placeholder="Ex.: perfil público, indicação, pesquisa própria" value={form.origem} onChange={(event) => atualizar("origem", event.target.value)} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="manual-origem-url">Link da fonte (opcional)</Label>
            <Input id="manual-origem-url" type="url" maxLength={2048} placeholder="https://..." value={form.origem_url} onChange={(event) => atualizar("origem_url", event.target.value)} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="manual-evidencia">O que você observou?</Label>
            <Textarea id="manual-evidencia" required minLength={8} maxLength={5000} rows={3} placeholder="Registre como pesquisou e o que encontrou. Não inclua estimativas de tráfego ou vendas." value={form.evidencia} onChange={(event) => atualizar("evidencia", event.target.value)} />
          </div>
          <label className="flex items-start gap-2 text-sm text-muted-foreground">
            <input className="mt-1 accent-primary" type="checkbox" required checked={confirmouBusca} onChange={(event) => setConfirmouBusca(event.target.checked)} />
            Confirmei em fontes públicas que não localizei um site oficial para este negócio.
          </label>

          {criar.error && <p role="alert" className="text-sm text-destructive">{criar.error.message}</p>}

          <DialogFooter>
            <Button type="button" variant="ghost" onClick={onFechar}>Cancelar</Button>
            <Button type="submit" disabled={criar.isPending || !confirmouBusca}>
              {criar.isPending ? "Salvando..." : "Salvar lead"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}