# Avança Navarro Transporte Universitário

Sistema web em Django para gestão de transporte universitário, com controle de alunos, rotas, paradas, assentos fixos, reservas esporádicas, ausências, lista diária e relatórios administrativos.

## Visão Geral

O projeto foi criado para centralizar a operação de um ônibus universitário com 42 assentos, organizados em 21 duplas. A aplicação substitui controles manuais por uma interface administrativa simples, permitindo acompanhar quem possui assento fixo, quem avisou ausência, quais vagas foram liberadas e quais alunos esporádicos fizeram reserva.

## Funcionalidades

- Cadastro de instituições, rotas e paradas.
- Cadastro de alunos fixos e esporádicos.
- Controle de aprovação e status dos alunos.
- Gestão de documentos dos alunos.
- Cadastro e atualização dos 42 assentos.
- Distribuição de assentos fixos.
- Registro de ausências.
- Reserva de vagas para alunos esporádicos.
- Geração de lista diária por rota e data.
- Relatórios administrativos de ocupação, alunos, ausências e reservas.
- Painel inicial com indicadores operacionais do dia.

## Regras de Negócio

- O ônibus possui 42 assentos.
- Cada assento tem um código único.
- Apenas alunos fixos podem possuir assento fixo.
- Um aluno não pode ter dois assentos fixos ativos.
- Um assento não pode ter dois vínculos fixos ativos.
- Uma ausência não pode ser duplicada para o mesmo aluno na mesma data.
- Um assento não pode receber duas reservas ativas na mesma data.
- Um aluno não pode ter duas reservas ativas na mesma data.
- Apenas aluno esporádico, ativo e aprovado pode reservar vaga esporádica.
- A reserva esporádica pode escolher automaticamente o primeiro assento disponível.
- A lista diária combina alunos fixos presentes e reservas esporádicas ativas.

## Tecnologias

- Python
- Django
- SQLite
- Django Templates
- Django Forms
- Django Admin
- CSS puro

## Estrutura

```text
config/
  settings.py
  urls.py

transporte/
  admin.py
  forms.py
  models.py
  tests.py
  urls.py
  views.py
  services/
  management/commands/
  migrations/

templates/
  base.html
  transporte/

static/
  css/styles.css

manage.py
requirements.txt
run_project.bat
```

## Como Rodar no Windows

Use Python 3.10 ou superior. Na pasta do projeto, execute no PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

Depois acesse:

```text
http://127.0.0.1:8000/
```

Depois de instalar as dependências e aplicar as migrações, também é possível iniciar o servidor pelo arquivo:

```powershell
.\run_project.bat
```

## Como Preparar os Assentos e os Dados de Demonstração

Execute os comandos abaixo após `python manage.py migrate`. Para criar ou atualizar apenas os 42 assentos padrão:

```powershell
python manage.py seed_seats
```

Para explorar o sistema com dados de exemplo, use um banco local dedicado à demonstração. O comando abaixo já carrega os assentos padrão e cria ou atualiza instituições, rotas, paradas, alunos e vínculos de assentos fixos de exemplo:

```powershell
python manage.py seed_demo
```

## Testes

Executar a suíte automatizada:

```powershell
python manage.py test
```

Verificar configurações do Django:

```powershell
python manage.py check
```

## Serviços Internos

As regras principais ficam em `transporte/services/`, mantendo as views mais simples.

Serviços principais:

- `register_student`
- `renew_student`
- `validate_documents`
- `assign_route`
- `assign_fixed_seat`
- `register_absence`
- `reserve_sporadic_seat`
- `generate_daily_list`
- `generate_admin_report`

## Telas Principais

- Início
- Alunos
- Instituições
- Rotas
- Paradas
- Documentos
- Assentos
- Assentos fixos
- Reservas esporádicas
- Lista diária
- Relatórios
- Admin Django em `/admin/`

## Próximas Melhorias

- Autenticação e perfis de acesso.
- Exportação CSV/PDF da lista diária.
- Relatórios financeiros ou mensalidades.
- Confirmação de embarque.
- Histórico operacional por aluno.
- Melhorias no painel administrativo.
