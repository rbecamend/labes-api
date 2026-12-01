"""Configuração mínima de ambiente para toda a suíte automatizada.

Alguns testes de repositório importam módulos/fixtures de `tests.routes` durante
sua própria coleta. Por isso, as credenciais sintéticas precisam existir no
escopo raiz de `tests`, antes da importação de `app.core.dependencies`.
Nenhum teste desta suíte deve abrir conexão com o warehouse usando estes dados.
"""

import os

os.environ.setdefault("DB_USER", "test")
os.environ.setdefault("DB_PASS", "test")
os.environ.setdefault("DB_HOST", "localhost")
os.environ.setdefault("DB_NAME", "test")
