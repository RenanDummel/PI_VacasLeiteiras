# PI Vacas Leiteiras

Projeto integrador (4º semestre) — sistema de gestão de rebanho leiteiro com monitoramento via coleiras (IoT). Atualmente em fase de protótipo visual: as telas existem, mas ainda não persistem dados reais.

## Stack

- Python + Django 5.2
- PostgreSQL (via [Supabase](https://supabase.com))

## Apps

- `contas` — login e cadastro de usuários
- `dashboard` — visão geral do rebanho
- `rebanho` — cadastro de vacas
- `relatorios` — relatórios de sensores (temperatura, umidade, pH, THI, localização)

## Como rodar

1. Crie e ative um ambiente virtual:
   ```bash
   python -m venv venv
   venv\Scripts\activate      # Windows
   ```
2. Instale as dependências:
   ```bash
   pip install -r requirements.txt
   ```
3. Copie `.env.example` para `.env` e preencha as credenciais do banco (Supabase) e `SECRET_KEY`:
   ```bash
   cp .env.example .env
   ```
4. Rode as migrations e suba o servidor:
   ```bash
   python manage.py migrate
   python manage.py runserver
   ```
