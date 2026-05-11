# Scripts utilitarios para desenvolvimento.
#
# Uso:
#   .\scripts\dev.ps1 up         # sobe Qdrant + backend
#   .\scripts\dev.ps1 down       # derruba
#   .\scripts\dev.ps1 logs       # tail de logs do backend
#   .\scripts\dev.ps1 test       # roda pytest em container ephemeral
#   .\scripts\dev.ps1 shell      # abre shell no container backend
#   .\scripts\dev.ps1 rebuild    # forca rebuild da imagem
#   .\scripts\dev.ps1 clean      # derruba tudo + remove volume (apaga dados!)
#   .\scripts\dev.ps1 status     # status dos containers + endpoints saudaveis

param(
    [Parameter(Position = 0)]
    [ValidateSet("up", "down", "logs", "test", "shell", "rebuild", "clean", "status", "help")]
    [string]$Command = "help"
)

$ErrorActionPreference = "Stop"
$ProjectRoot = (Get-Item $PSScriptRoot).Parent.FullName
Set-Location $ProjectRoot

switch ($Command) {
    "up" {
        Write-Host "Subindo stack..." -ForegroundColor Cyan
        docker compose up -d --build
        Write-Host "OK. Logs: .\scripts\dev.ps1 logs" -ForegroundColor Green
    }
    "down" {
        docker compose down
    }
    "logs" {
        docker compose logs -f backend
    }
    "rebuild" {
        docker compose build --no-cache backend
        docker compose up -d backend
    }
    "shell" {
        docker compose exec backend sh
    }
    "test" {
        Write-Host "Rodando testes em container ephemeral..." -ForegroundColor Cyan
        docker run --rm `
            -v "${ProjectRoot}\back-end:/app" `
            -w /app `
            --user root `
            -e OPENAI_API_KEY=sk-test `
            -e QDRANT_ENDPOINT=http://localhost:6333 `
            trab-chatbotrag-backend `
            sh -c "pip install -r requirements-dev.txt --quiet && pytest tests/ -v --tb=short"
    }
    "clean" {
        Write-Warning "Vai apagar o volume do Qdrant (perde todos os documentos indexados)."
        $confirm = Read-Host "Confirma? [s/N]"
        if ($confirm -eq "s") {
            docker compose down -v
            Write-Host "OK." -ForegroundColor Green
        } else {
            Write-Host "Cancelado." -ForegroundColor Yellow
        }
    }
    "status" {
        docker compose ps
        Write-Host ""
        Write-Host "Endpoints:" -ForegroundColor Cyan
        try {
            $h = (Invoke-WebRequest -Uri "http://localhost:8000/health" -UseBasicParsing -TimeoutSec 3).Content
            Write-Host "  backend  /health  -> $h" -ForegroundColor Green
        } catch {
            Write-Host "  backend  /health  -> OFFLINE" -ForegroundColor Red
        }
        try {
            $q = (Invoke-WebRequest -Uri "http://localhost:6333/healthz" -UseBasicParsing -TimeoutSec 3).Content
            Write-Host "  qdrant   /healthz -> $q" -ForegroundColor Green
        } catch {
            Write-Host "  qdrant   /healthz -> OFFLINE" -ForegroundColor Red
        }
    }
    "help" {
        @"
Trabalho Chatbot RAG - dev scripts

  up       - sobe Qdrant + backend
  down     - derruba os containers (dados persistem)
  logs     - tail dos logs do backend
  test     - roda pytest (36 testes em ~3s)
  shell    - abre shell dentro do container backend
  rebuild  - forca rebuild sem cache
  clean    - derruba e apaga volume (perde indexados!)
  status   - mostra status dos containers + endpoints
  help     - essa ajuda
"@
    }
}
