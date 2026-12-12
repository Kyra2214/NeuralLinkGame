#!/usr/bin/env bash
# snapshot_test_round.sh — snapshot do repositório por rodada de testes.
#
# Contexto honesto (auditoria §5, AUDITORIA-COMPLETA-2026-12-11.md): NÃO
# existe banco remoto consultado pelos testes — zero imports de rede, zero
# syscalls de rede medidas (strace), 0 consultas remotas por rodada. A
# "fonte de verdade" aqui é o COMMIT GIT, não um banco. Por isso o snapshot
# desta rodada é do ESTADO DO REPOSITÓRIO naquele commit: um arquivo
# imutável, somente leitura, contra o qual os testes da rodada rodam.
#
# O que o script faz, em ordem:
#   1. Identifica o commit exato validado (HEAD) e regista branch, data e
#      estado da árvore (limpa ou lista de ficheiros sujos).
#   2. Cria um snapshot local consistente do repositório naquele commit
#      (git archive -> tar, sem .git), numa estrutura isolada e somente
#      leitura, com hash SHA-256 do tarball para verificar integridade.
#   3. Configura os testes da rodada para usar EXCLUSIVAMENTE o snapshot
#      (cwd = snapshot, PYTHONPATH = <snapshot>/src, sem escrita de
#      bytecode, sem cache do pytest, TMPDIR=~/tmp-nlg).
#   4. Ao terminar, regista no manifesto: commit, integridade (hash do
#      tarball re-verificado), tempos, tamanho e resultados.
#   5. Consultas remotas: 0 antes, 0 depois — o script não faz nenhuma
#      operação de rede; regista isso explicitamente no manifesto.
#
# Uso:
#   scripts/snapshot_test_round.sh --round-name NOME [--tests "a b c"]
#       [--base-dir DIR] [--allow-dirty] [--skip-tests]
#
#   --round-name   obrigatório; vira <base>/<round>-<shortsha>/
#   --tests        ficheiros/pastas de teste (relativos à raiz do repo);
#                  por omissão: tests/test_medicao_fase3_onda2.py
#   --base-dir     onde vivem os snapshots (omissão: ~/workspace/nlg-test-snapshots)
#   --allow-dirty  aceita árvore suja (regista a lista no manifesto);
#                  sem isto, árvore suja aborta a rodada.
#   --skip-tests   só cria o snapshot e o manifesto, sem rodar testes.
#
# Saída da rodada: <snapshot>/MANIFESTO-RODADA.json + <snapshot>/test-run.log
# (o log só existe quando os testes rodam).
#
# Requisitos: git, tar, sha256sum, python3; o venv de testes em
# ~/workspace/nlg-musa-venv (o python do sistema não tem pytest).
set -euo pipefail

ROUND_NAME=""
TESTS="tests/test_medicao_fase3_onda2.py"
BASE_DIR="${HOME}/workspace/nlg-test-snapshots"
ALLOW_DIRTY=0
SKIP_TESTS=0

while [ $# -gt 0 ]; do
    case "$1" in
        --round-name) ROUND_NAME="$2"; shift 2 ;;
        --tests) TESTS="$2"; shift 2 ;;
        --base-dir) BASE_DIR="$2"; shift 2 ;;
        --allow-dirty) ALLOW_DIRTY=1; shift ;;
        --skip-tests) SKIP_TESTS=1; shift ;;
        *) echo "opção desconhecida: $1" >&2; exit 2 ;;
    esac
done

[ -n "$ROUND_NAME" ] || { echo "--round-name é obrigatório" >&2; exit 2; }

REPO_ROOT="$(git rev-parse --show-toplevel)"
cd "$REPO_ROOT"

COMMIT="$(git rev-parse HEAD)"
SHORT="$(git rev-parse --short HEAD)"
BRANCH="$(git branch --show-current || echo "(detached)")"
TIMESTAMP="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
DIRTY="$(git status --porcelain || true)"

if [ -n "$DIRTY" ] && [ "$ALLOW_DIRTY" -eq 0 ]; then
    echo "ÁRVORE SUJA — a rodada exige commit limpo (ou --allow-dirty):" >&2
    echo "$DIRTY" >&2
    exit 1
fi

SNAPSHOT_DIR="${BASE_DIR}/${ROUND_NAME}-${SHORT}"
TARBALL="${BASE_DIR}/${ROUND_NAME}-${SHORT}.tar"
mkdir -p "$BASE_DIR"
[ -e "$SNAPSHOT_DIR" ] && { echo "snapshot já existe: $SNAPSHOT_DIR" >&2; exit 1; }
[ -e "$TARBALL" ] && { echo "tarball já existe: $TARBALL" >&2; exit 1; }

echo "== snapshot_test_round: $ROUND_NAME"
echo "   commit: $COMMIT ($BRANCH)"
echo "   snapshot: $SNAPSHOT_DIR"

# 1. Criação do snapshot (tempo medido).
CREATE_START="$(date +%s.%N)"
git archive --format=tar HEAD > "$TARBALL"
TARBALL_SHA="$(sha256sum "$TARBALL" | cut -d' ' -f1)"
mkdir -p "$SNAPSHOT_DIR"
tar -xf "$TARBALL" -C "$SNAPSHOT_DIR"
# Somente leitura: nenhum teste da rodada pode escrever no snapshot.
chmod -R a-w "$SNAPSHOT_DIR"
chmod u+w "$SNAPSHOT_DIR"  # permite remover o diretório depois; ficheiros seguem só-leitura
CREATE_END="$(date +%s.%N)"
CREATE_SECS="$(python3 -c "print(f'{$CREATE_END - $CREATE_START:.2f}')")"
SNAPSHOT_SIZE="$(du -sb "$SNAPSHOT_DIR" | cut -f1)"
SNAPSHOT_FILES="$(find "$SNAPSHOT_DIR" -type f | wc -l)"

# 2. Integridade: o tarball re-lido tem de ter o mesmo hash.
VERIFY_SHA="$(sha256sum "$TARBALL" | cut -d' ' -f1)"
[ "$VERIFY_SHA" = "$TARBALL_SHA" ] || { echo "INTEGRIDADE FALHOU" >&2; exit 1; }

# 3. Rodada de testes exclusivamente contra o snapshot.
TEST_EXIT=0
TEST_SECS="null"
TEST_SUMMARY="null"
if [ "$SKIP_TESTS" -eq 0 ]; then
    VENV_PY="${HOME}/workspace/nlg-musa-venv/bin/python"
    TEST_START="$(date +%s.%N)"
    set +e
    (cd "$SNAPSHOT_DIR" && \
        TMPDIR="${HOME}/tmp-nlg" PYTHONDONTWRITEBYTECODE=1 \
        PYTHONPATH="${SNAPSHOT_DIR}/src" "$VENV_PY" -m pytest $TESTS \
        -q -p no:cacheprovider > "${SNAPSHOT_DIR}/test-run.log" 2>&1)
    TEST_EXIT=$?
    set -e
    TEST_END="$(date +%s.%N)"
    TEST_SECS="$(python3 -c "print(f'{$TEST_END - $TEST_START:.2f}')")"
    TEST_SUMMARY="$(tail -n 3 "${SNAPSHOT_DIR}/test-run.log" | tr '\n' ' ' | sed 's/"/\\"/g')"
    echo "   testes: exit=$TEST_EXIT em ${TEST_SECS}s (log: ${SNAPSHOT_DIR}/test-run.log)"
fi

# 4. Manifesto da rodada (via variáveis de ambiente; heredoc citado para
#    não haver expansão do shell dentro do Python).
#    Nota: o manifesto vive FORA do snapshot (que é só-leitura); o tarball
#    fica ao lado, para re-verificação futura.
if [ -n "$DIRTY" ]; then TREE_DIRTY=true; else TREE_DIRTY=false; fi
DIRTY_JSON="$(printf '%s' "$DIRTY" | python3 -c "import sys,json; print(json.dumps([l for l in sys.stdin.read().splitlines() if l.strip()]))")"
export MANIFEST_PATH="${BASE_DIR}/${ROUND_NAME}-${SHORT}.MANIFESTO-RODADA.json"
export M_ROUND="$ROUND_NAME" M_TIMESTAMP="$TIMESTAMP" M_COMMIT="$COMMIT"
export M_SHORT="$SHORT" M_BRANCH="$BRANCH" M_TREE_DIRTY="$TREE_DIRTY"
export M_DIRTY_JSON="$DIRTY_JSON" M_SNAPSHOT_DIR="$SNAPSHOT_DIR"
export M_TARBALL="$TARBALL" M_TARBALL_SHA="$TARBALL_SHA"
export M_VERIFY_SHA="$VERIFY_SHA" M_SIZE="$SNAPSHOT_SIZE"
export M_FILES="$SNAPSHOT_FILES" M_CREATE_SECS="$CREATE_SECS"
export M_TESTS="$TESTS" M_SKIP_TESTS="$SKIP_TESTS" M_TEST_EXIT="$TEST_EXIT"
export M_TEST_SECS="$TEST_SECS" M_TEST_SUMMARY="$TEST_SUMMARY"
export M_TMPDIR="${HOME}/tmp-nlg"
python3 - <<'PYEOF'
import json, os

def num(value):
    return None if value == "null" else float(value)

manifest = {
    "round": os.environ["M_ROUND"],
    "timestamp_utc": os.environ["M_TIMESTAMP"],
    "source_of_truth": "commit git (nao existe banco remoto; ver AUDITORIA-COMPLETA-2026-12-11.md §5)",
    "commit": os.environ["M_COMMIT"],
    "commit_short": os.environ["M_SHORT"],
    "branch": os.environ["M_BRANCH"],
    "tree_dirty": os.environ["M_TREE_DIRTY"] == "true",
    "dirty_files": json.loads(os.environ["M_DIRTY_JSON"]),
    "snapshot_dir": os.environ["M_SNAPSHOT_DIR"],
    "tarball": os.environ["M_TARBALL"],
    "tarball_sha256": os.environ["M_TARBALL_SHA"],
    "tarball_sha256_reverified": os.environ["M_VERIFY_SHA"],
    "integrity_ok": os.environ["M_VERIFY_SHA"] == os.environ["M_TARBALL_SHA"],
    "snapshot_size_bytes": int(os.environ["M_SIZE"]),
    "snapshot_files": int(os.environ["M_FILES"]),
    "snapshot_creation_seconds": float(os.environ["M_CREATE_SECS"]),
    "tests": os.environ["M_TESTS"],
    "tests_skipped": os.environ["M_SKIP_TESTS"] == "1",
    "tests_exit_code": int(os.environ["M_TEST_EXIT"]),
    "tests_seconds": num(os.environ["M_TEST_SECS"]),
    "tests_summary": os.environ["M_TEST_SUMMARY"],
    "remote_queries_before": 0,
    "remote_queries_after": 0,
    "remote_queries_note": "nenhuma operacao de rede nesta rodada: git archive e pytest sao locais; 0 consultas remotas antes e depois",
    "tmpdir": os.environ["M_TMPDIR"],
}
with open(os.environ["MANIFEST_PATH"], "w") as f:
    json.dump(manifest, f, indent=2, ensure_ascii=False)
    f.write("\n")
print(f"   manifesto: {os.environ['MANIFEST_PATH']}")
PYEOF

# O manifesto e o log de testes ficam legíveis fora do snapshot; o log de
# testes foi escrito dentro do snapshot durante a rodada — movê-lo para
# fora exigiria escrita no snapshot, por isso fica onde está (o diretório
# pode ser removido com chmod + rm -rf, ver README de testes).
echo "== fim da rodada $ROUND_NAME (exit=$TEST_EXIT)"
exit "$TEST_EXIT"
