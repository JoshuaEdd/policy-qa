#!/usr/bin/env bash
# Paced terminal demo of the Policy Q&A API (Git Bash, macOS or Linux).
# Start the server first in another terminal:  python -m app
# Then run:  bash scripts/demo.sh   (optionally: URL=http://localhost:8000 bash scripts/demo.sh)

URL="${URL:-http://localhost:8000}"
export PYTHONIOENCODING=utf-8   # so json.tool can print non-ASCII characters on a Windows console

heading() {
  echo
  echo "=================================================================="
  echo "  $1"
  echo "=================================================================="
}

pause() {
  echo
  read -r -p "Press Enter to continue..." _
}

ask() {
  curl -s -X POST "$URL/ask" \
    -H "Content-Type: application/json" \
    -d "{\"question\": \"$1\"}" | python -m json.tool
}

heading "1. Health check: GET /health"
curl -s "$URL/health" | python -m json.tool
pause

heading "2. Simple question: How much paternity leave do I get?"
ask "How much paternity leave do I get?"
pause

heading "3. Multi-document question (hotel limit + approvals): two citations"
ask "I stayed in a hotel costing NGN 70,000 per night on a domestic work trip. Is that within the limit, and who needs to approve my claim?"
pause

heading "4. Not covered by the policies: refusal with no citations"
ask "Can I bring my dog to the office?"
pause

heading "5. Invalid input: empty question returns HTTP 422"
curl -s -i -X POST "$URL/ask" \
  -H "Content-Type: application/json" \
  -d '{"question": ""}'
echo
echo
echo "Demo finished."
