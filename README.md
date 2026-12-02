# ProspectOS Demo

CRM local para demonstrar cadastro manual de oportunidades, evidência informada e acompanhamento de entrega. O sistema não busca contatos, não envia mensagens e não aciona nenhuma API externa nesta edição.

> **Créditos.** Recorte adaptado do [ProspectOS de nando0x](https://github.com/nando0x/ProspectOS), criado por Fernando. Consulte [LICENSE](LICENSE). Esta versão preserva os créditos do projeto-base e destaca os fluxos locais de oportunidade manual, diagnóstico contextual e registro de entrega. Não é uma versão oficial do upstream.

## O que demonstrar

1. Em **Adicionar manualmente**, preencha nome, cidade, fonte e evidência de uma empresa fictícia. O sistema valida campos e bloqueia outro cadastro com o mesmo nome e cidade normalizados.
2. Abra o card, compare a fonte informada e altere o status. Lista e quadro Kanban usam a mesma base.
3. Depois de marcar o lead como **Fechou**, registre ou desfaça a entrega. O registro guarda a data e hora no SQLite.
4. Baixe o diagnóstico PDF local ou exporte um CSV filtrado. O relatório descreve a evidência informada, não faz auditoria automática nem confirma que um site não existe.

## Rodar no computador

Pré-requisitos: Python 3.12+ e Node.js 22.12+ ou 24 LTS. Instale as dependências apenas para desenvolver ou executar esta cópia.

**Terminal do servidor, a partir da raiz:**

```bash
cd backend
python -m venv .venv
# Ative o ambiente virtual conforme o seu sistema.
python -m pip install -r requirements.txt
python app.py
```

**Terminal da interface, a partir da raiz:**

```bash
cd frontend
npm ci
npm run dev
```

Abra `http://127.0.0.1:5173`. O Vite encaminha `/api` para `127.0.0.1:5000`. Como alternativa, execute `npm run build` e abra `http://127.0.0.1:5000`; o Flask serve os arquivos compilados.

## Estrutura

| Área | Responsabilidade |
| --- | --- |
| `frontend/src/pages/LeadsMapsPage.tsx` | Lista e quadro das oportunidades; nesta versão, o nome do arquivo é legado, mas não há integração com o Maps. |
| `CadastroManualModal.tsx` / `LeadEntregaControl.tsx` | Formulário de cadastro e controle de entrega. |
| `frontend/src/services/` | Chamadas HTTP relativas para a API local. |
| `backend/app.py` | Inicializa a aplicação Flask/Waitress e serve a interface compilada, quando disponível. |
| `backend/rotas_leads.py` | Validação, CRUD, status, histórico, observações, tags e datas de acompanhamento. |
| `backend/schema.py` / `backend/db.py` | Migrações herdadas e conexões SQLite; o arquivo criado fica em `backend/.demo-data/leads.db`. |
| `backend/diagnostico.py` | Cria o PDF com fpdf2, sem autenticação nem chamadas externas. |

## API local: da ação ao banco

| Ação | Requisição | Resposta / efeito |
| --- | --- | --- |
| Abrir lista e indicadores | `GET /api/leads`, `GET /api/metricas`, `GET /api/nichos` | Leitura SQLite; lista paginada, contadores e opções de filtro. |
| Salvar o cadastro manual | `POST /api/leads/manual` | JSON com `nome`, `cidade`, `origem`, `evidencia` e campos opcionais. Retorna `201` com o identificador; `400` para entrada inválida e `409` para duplicata. |
| Alterar etapa / registrar entrega | `POST /api/leads/:id/status`, `POST /api/leads/:id/entrega` | Primeiro altera o funil e grava histórico; segundo aceita `entregue: true/false`, grava data ou limpa registro. Marcar como entregue exige etapa `fechou`. |
| Editar e consultar | `GET /api/leads/:id/historico`, `POST /api/leads/:id/observacoes`, `/tags`, `/followup` | Retorna mudanças de status e guarda observações, etiquetas e próximas ações. |
| Exportar | `GET /api/leads/:id/diagnostico.pdf`, `GET /api/exportar` | Gera PDF/CSV localmente e devolve como download. |

**Fora do recorte:** scraping, busca Google/Instagram, WhatsApp, provedores de IA, PageSpeed, credenciais e atualizador de desktop. Não coloque dados reais na demonstração nem exponha o servidor na internet: não há autenticação multiusuário.

## Testes

Depois de instalar as dependências Python, a partir de `backend/`:

```bash
python -m unittest discover -s tests -v
```

Os testes usam uma base temporária e o cliente de teste Flask, sem conexão externa. Referências: [Flask](https://flask.palletsprojects.com/) · [SQLite no Python](https://docs.python.org/3/library/sqlite3.html) · [Vite](https://vite.dev/) · [fpdf2](https://py-pdf.github.io/fpdf2/).

## English summary

An attributed MIT-derived portfolio demo of Fernando’s ProspectOS, focused on local lead registration, delivery tracking, and diagnostic output with fictional data. No external outreach integrations are enabled in this demo.
