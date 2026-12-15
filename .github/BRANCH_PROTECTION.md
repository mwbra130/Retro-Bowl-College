# Protect main

Repository administration permission is required to change branch protection. The connected GitHub integration cannot configure it, so the owner must do this in Settings > Rules > Rulesets (or Settings > Branches).

Target: main.
- Require pull requests before merging.
- Require the successful validate check from .github/workflows/ci.yml.
- After their first successful runs, require the CodeQL checks named Analyze Kotlin and Java and Analyze Python automation.
- Require review conversations to be resolved.
- Block force pushes and branch deletion.
- Do not require an approval from another person if that would prevent the owner from merging.
- Select exact check names only after GitHub has recorded a successful run.
