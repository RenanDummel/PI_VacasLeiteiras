# PI Vacas Leiteiras

Projeto integrador (4º semestre) — sistema de gestão de rebanho leiteiro com monitoramento via coleiras (IoT). O login usa o Supabase Auth, e as telas de rebanho, coleiras e relatórios leem e gravam dados reais no Postgres do Supabase.

## Stack

- Python + Django 5.2
- PostgreSQL (via [Supabase](https://supabase.com))
- Autenticação via [Supabase Auth](https://supabase.com/docs/guides/auth) (REST, sem SDK)

## Apps

- `contas` — login, sessão e permissões (cargos)
- `dashboard` — visão geral do rebanho
- `rebanho` — cadastro de vacas
- `usuarios` — gestão de usuários (somente administradores): criar, editar, redefinir senha e excluir
- `colares` — inventário de coleiras: leitura mais recente, vínculo com as vacas e alerta de coleiras que pararam de reportar
- `ordenhas` — lançamento manual da ordenha: litros de cada vaca por data e horário, lista do dia e exclusão de lançamentos errados
- `relatorios` — relatórios de produção × temperatura corporal, umidade do estábulo, pH da água e estresse térmico (THI), com exportação em PDF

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

Login e gestão de contas chamam a API de Auth do Supabase diretamente via `requests` (sem SDK) — ver `contas/supabase_auth.py`. A sessão do usuário (tokens + nome/cargo) fica salva na sessão do Django; não há tabela local de usuários.

- Por padrão, o Supabase exige confirmação de e-mail antes do primeiro login. Para testar localmente sem configurar SMTP, desative em **Authentication → Providers → Email → "Confirm email"** no painel do projeto.
- Em **Configurações** o usuário edita nome, e-mail e senha. Trocar o e-mail e alterar a senha pedem a senha atual; o novo e-mail só vale depois do link de confirmação enviado pelo Supabase.
- **Excluir conta** (em Configurações) e a tela **Usuários** usam a rota de admin do Supabase Auth, que exige a chave `service_role`. Defina `SUPABASE_SERVICE_ROLE_KEY` no `.env` (**Project Settings → API Keys**). Ela é secreta: fica só no servidor, nunca no front-end nem no Git. Sem ela, essas funções aparecem como "não habilitadas".
- `dashboard`, `rebanho` e `relatorios` exigem login (`@login_required` de `contas/decorators.py`); sem sessão válida, o acesso redireciona para `/`.

## Cargos e usuários

- Não há tela de cadastro: as contas são criadas por um **administrador** na tela **Usuários** (menu visível só para administradores). Ele pode criar, editar (nome, e-mail, cargo), redefinir a senha e excluir qualquer conta, **menos a própria** (essa fica em Configurações). A regra é aplicada no servidor, que ainda confere o cargo no Supabase a cada acesso à tela.
- O cargo (`operador` ou `administrador`) fica em `app_metadata` da conta no Supabase, que só a chave de servidor altera. Não use `user_metadata` para isso: o próprio usuário consegue editá-lo pela API pública e se promover.
- **Primeiro administrador:** como o cargo agora é lido de `app_metadata`, promova uma conta existente pelo terminal (precisa da `SUPABASE_SERVICE_ROLE_KEY`):
  ```bash
  python manage.py definir_cargo pessoa@fazenda.com administrador
  ```
  Contas criadas antes dessa mudança têm o cargo em `user_metadata` e passam a valer como `operador` até serem promovidas.
- Recomendado: em **Authentication → Sign In / Providers**, desative **Allow new users to sign up**. Sem a tela de cadastro, quem tiver a chave pública ainda poderia criar uma conta direto pela API do Supabase (com acesso de operador).
