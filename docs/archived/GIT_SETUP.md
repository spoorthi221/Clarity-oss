# Git Setup Guide for Clarity

Initialize your git repository to track changes.

## Quick Setup

```bash
cd /Users/spoorthiv/Desktop/clarity

# Initialize git
git init

# Add all files
git add .

# Initial commit
git commit -m "Phase 0: Foundation setup - project structure, backend, frontend scaffolds"

# View status
git status
git log --oneline
```

## Next Steps

### Create Remote Repository (GitHub/GitLab)

1. **Create repo on GitHub:**
   - Go to https://github.com/new
   - Name: `clarity`
   - Description: "India-first market intelligence AI"
   - Public/Private: Your choice
   - Click "Create repository"

2. **Connect local to remote:**
   ```bash
   # Add remote (replace USERNAME/clarity with your repo)
   git remote add origin https://github.com/USERNAME/clarity.git
   
   # Verify
   git remote -v
   ```

3. **Push to remote:**
   ```bash
   # First push (sets up tracking)
   git branch -M main
   git push -u origin main
   ```

### Branch Strategy

For development, use feature branches:

```bash
# Create feature branch
git checkout -b feature/phase-1-data-ingestion

# Make changes...

# Commit
git add .
git commit -m "Phase 1: Add NSE data downloader"

# Push
git push -u origin feature/phase-1-data-ingestion

# Create Pull Request on GitHub when ready
```

### Commit Message Convention

Follow this format for clarity:

```
[PHASE] Brief description

Longer explanation if needed.

- Related changes
- More details
```

**Examples:**
```
[PHASE_0] Create backend scaffold with FastAPI
[PHASE_1] Implement NSE bhavcopy ingestion
[PHASE_2] Add query classifier for EDUCATIONAL queries
[PHASE_3] Implement market snapshot service
```

### Useful Git Commands

```bash
# View changes
git status
git diff

# View history
git log --oneline
git log --graph --oneline --all

# Undo changes
git checkout -- FILE           # Discard changes to file
git reset HEAD~1               # Undo last commit (keep changes)
git revert COMMIT_SHA          # Create new commit that undoes changes

# Stash work temporarily
git stash
git stash pop

# Merge branches
git checkout main
git merge feature/my-feature
```

---

**Your project is now ready for version control!**
