# PI Vacas Leiteiras

Projeto integrador (4º semestre) — sistema de gestão de rebanho leiteiro com monitoramento via coleiras (IoT). Login/cadastro já usam autenticação real via Supabase Auth; as demais telas (rebanho, relatórios) ainda são protótipo visual e não persistem dados reais.

## Stack

- Python + Django 5.2
- PostgreSQL (via [Supabase](https://supabase.com))
- Autenticação via [Supabase Auth](https://supabase.com/docs/guides/auth) (REST, sem SDK)

## Apps

- `contas` — login e cadastro de usuários
- `dashboard` — visão geral do rebanho
- `rebanho` — cadastro de vacas
- `relatorios` — relatórios de sensores (temperatura, umidade, pH, THI, localização)

## Como rodar

1. Crie e ative um ambiente virtual:

   **Windows:**
   ```bash
   python -m venv venv
   venv\Scripts\activate
   ```

   **Linux/macOS:**
   ```bash
   python -m venv venv
   source venv/bin/activate
   ```

   Com o ambiente ativo, aparece `(venv)` no início do prompt. Para sair dele, use `deactivate`.
   
2. Instale as dependências:
   ```bash
   pip install -r requirements.txt
   ```
3. Copie `.env.example` para `.env` e preencha as credenciais do banco (Supabase), `SECRET_KEY`, `SUPABASE_URL` e `SUPABASE_ANON_KEY`:
   ```bash
   cp .env.example .env
   ```
   `SUPABASE_URL` e `SUPABASE_ANON_KEY` ficam em **Project Settings → API** no painel do Supabase. É a mesma instância do banco, mas o Auth usa essas credenciais próprias (não as do Postgres).
4. Rode as migrations e suba o servidor:
   ```bash
   python manage.py migrate
   python manage.py runserver
   ```

## Autenticação

Login e cadastro chamam a API de Auth do Supabase diretamente via `requests` (sem SDK) — ver `contas/supabase_auth.py`. A sessão do usuário (tokens + nome/cargo) fica salva na sessão do Django; não há tabela local de usuários.

- Por padrão, o Supabase exige confirmação de e-mail antes do primeiro login. Para testar localmente sem configurar SMTP, desative em **Authentication → Providers → Email → "Confirm email"** no painel do projeto.
- `dashboard`, `rebanho` e `relatorios` exigem login (`@login_required` de `contas/decorators.py`); sem sessão válida, o acesso redireciona para `/`.
