Output demo_raw.mp4
Set Shell "bash"
Set Width 1280
Set Height 720
Set FontSize 18
Set Theme "Dracula"
Set TypingSpeed 40ms
Set Framerate 15
Set Padding 24

Hide
Type `cd 'C:/Users/Eddy Concept/Documents/policy-qa' && source .venv/Scripts/activate && export PYTHONIOENCODING=utf-8 && rm -f server.log && PS1='(.venv) $ ' && clear`
Enter
Wait /\$$/

# ---- section 1: visible 32.03s ----
Hide
Type `clear; echo '# Start the server (loads 10 policies, builds the BM25 + embedding index)'; echo`
Enter
Wait /\$$/
Show
Type `python -m app > server.log 2>&1 &`
Sleep 500ms
Hide
Enter
Type `until curl -sf localhost:8000/health >/dev/null; do sleep 2; done`
Enter
Wait@600s /\$$/
Show
Type `tail -n 5 server.log`
Sleep 500ms
Hide
Enter
Wait@180s /\$$/
Show
Sleep 0s
Sleep 28912ms

# ---- section 2: visible 7.95s ----
Hide
Type `clear; echo '# Step 1: health check'; echo`
Enter
Wait /\$$/
Show
Type `curl -s localhost:8000/health | python -m json.tool`
Sleep 500ms
Hide
Enter
Wait@180s /\$$/
Show
Sleep 5408ms

# ---- section 3: visible 29.64s ----
Hide
Type `clear; echo '# Step 2: simple question'; echo`
Enter
Wait /\$$/
Show
Type `curl -s -X POST localhost:8000/ask -H "Content-Type: application/json" -d '{"question": "How much paternity leave do I get?"}' | python -m json.tool`
Sleep 500ms
Hide
Enter
Wait@180s /\$$/
Show
Sleep 23220ms

# ---- section 4: visible 34.91s ----
Hide
Type `clear; echo '# Step 3: multi-document question (two citations)'; echo`
Enter
Wait /\$$/
Show
Type `curl -s -X POST localhost:8000/ask -H "Content-Type: application/json" -d '{"question": "I stayed in a hotel costing NGN 70,000 per night on a domestic work trip. Is that within the limit, and who needs to approve my claim?"}' | python -m json.tool`
Sleep 500ms
Hide
Enter
Wait@180s /\$$/
Show
Sleep 24488ms

# ---- section 5: visible 19.24s ----
Hide
Type `clear; echo '# Step 4: not covered by the policies (refusal)'; echo`
Enter
Wait /\$$/
Show
Type `curl -s -X POST localhost:8000/ask -H "Content-Type: application/json" -d '{"question": "Can I bring my dog to the office?"}' | python -m json.tool`
Sleep 500ms
Hide
Enter
Wait@180s /\$$/
Show
Sleep 12857ms

# ---- section 6: visible 24.02s ----
Hide
Type `clear; echo '# Step 5: empty question returns HTTP 422'; echo`
Enter
Wait /\$$/
Show
Type `curl -s -i -X POST localhost:8000/ask -H "Content-Type: application/json" -d '{"question": ""}'; echo`
Sleep 500ms
Hide
Enter
Wait@180s /\$$/
Show
Sleep 19482ms

# ---- section 7: visible 41.74s ----
Hide
Type `clear; echo '# Tests (recorded earlier: the suite takes about 5 minutes) and evaluation results'; echo`
Enter
Wait /\$$/
Show
Type `cat pytest_output.txt`
Sleep 500ms
Hide
Enter
Wait@180s /\$$/
Show
Sleep 6s
Hide
Type `clear; echo '# Final evaluation: results.csv'; echo`
Enter
Wait /\$$/
Show
Type `python -c "import csv; [print(r['id'].rjust(2), r['outcome'].ljust(16), r['citations']) for r in csv.DictReader(open('results.csv', encoding='utf-8'))]"`
Sleep 500ms
Hide
Enter
Wait@180s /\$$/
Show
Sleep 6s
Type `kill %1`
Sleep 500ms
Hide
Enter
Wait@180s /\$$/
Show
Sleep 0s
Sleep 21036ms
