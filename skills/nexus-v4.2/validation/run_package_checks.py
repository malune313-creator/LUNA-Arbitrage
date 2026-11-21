from pathlib import Path
import csv, re, sys
ROOT=Path(__file__).resolve().parents[1]
checks=[]
def check(name, condition):
    checks.append((name, bool(condition)))
core=(ROOT/'SKILL.md').read_text()
check('frontmatter version 4.2.0', 'version: 4.2.0' in core.split('---',2)[1])
check('NEXUS First-Call Gate', 'NEXUS First-Call Governance' in core and 'before selecting or invoking any other specialist skill' in core)
check('compact core under 500 lines', len(core.splitlines()) < 500)
check('v4.1 methodology preserved', (ROOT/'references/nexus_v4_1_full_methodology.md').exists())
check('adaptive routing protocol linked', (ROOT/'protocols/adaptive_skill_routing.md').exists() and 'protocols/adaptive_skill_routing.md' in core)
check('security protocol exists', (ROOT/'protocols/skill_security_and_trust.md').exists())
check('handoff template exists', (ROOT/'templates/skill_handoff_contract.md').exists())
check('skill registry CSV schema', (ROOT/'templates/skill_registry.csv').exists() and len(next(csv.reader((ROOT/'templates/skill_registry.csv').open()))) >= 10)
check('host bootstrap adapter exists', (ROOT/'adapters/HOST_BOOTSTRAP.md').exists())
evals=(ROOT/'validation/nexus_v42_behavioral_eval_suite.md').read_text()
check('24 behavioral scenarios defined', len(re.findall(r'^\d+\. ', evals, re.M)) >= 24)
check('behavioral status caveat', 'Test specifications only' in evals and 'NOT VERIFIED' in (ROOT/'adapters/HOST_BOOTSTRAP.md').read_text())
check('Superpowers subordinate integration', 'Superpowers integration policy' in core and 'not a replacement for NEXUS' in core)
check('12-step / 14-stage distinction retained', '14-stage engineering lifecycle' in core and '12-step operating cycle' in core)
# Validate local markdown links in markdown files
bad=[]
for p in ROOT.rglob('*.md'):
    txt=p.read_text(errors='replace')
    for target in re.findall(r'\[[^\]]*\]\(([^)]+)\)', txt):
        if target.startswith(('http://','https://','#','mailto:')): continue
        dest=(p.parent/target.split('#')[0]).resolve()
        if not dest.exists(): bad.append((str(p.relative_to(ROOT)),target))
check('local markdown links', not bad)
# Inventory manifest is generated after checker; verify file listing matches actual files except manifest/checker output itself
manifest=ROOT/'PACKAGE_MANIFEST.md'
if manifest.exists():
    listed=set(re.findall(r'^  ([^\n]+)$', manifest.read_text(), re.M))
    actual={str(p.relative_to(ROOT)) for p in ROOT.rglob('*') if p.is_file() and p.name!='PACKAGE_MANIFEST.md'}
    check('manifest inventory', listed==actual)
else: check('manifest inventory', False)
for n,ok in checks: print(('PASS' if ok else 'FAIL')+' | '+n)
print(f'RESULT: {sum(v for _,v in checks)}/{len(checks)} PASS; {sum(not v for _,v in checks)} FAIL')
sys.exit(0 if all(v for _,v in checks) else 1)
