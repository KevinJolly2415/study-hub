import os
import sys
import json
import time
import subprocess
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(r"C:\Users\kevin\.gemini\antigravity\scratch\study-slides-hub")
SOURCE_DIR = Path(r"C:\Users\kevin\Studies\SFIT\5th Sem")
MANIFEST_PATH = PROJECT_ROOT / "public" / "data" / "manifest.json"
VALID_EXTS = {".pdf", ".ppt", ".pptx", ".png"}

def get_subjects_on_disk():
    if not SOURCE_DIR.exists():
        return []
    subs = []
    for item in SOURCE_DIR.iterdir():
        if item.is_dir() and not item.name.startswith("."):
            subs.append(item.name)
    return sorted(subs, key=lambda s: s.upper())

def detect_changes():
    if not MANIFEST_PATH.exists():
        return {}

    try:
        with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
            manifest = json.load(f)
    except Exception:
        return {}

    known_files = {}
    for sub in manifest.get("subjects", []):
        for deck in sub.get("decks", []):
            orig = deck.get("originalFile")
            if orig:
                try:
                    known_files[Path(orig).resolve()] = deck
                except Exception:
                    pass

    changed = {}
    if not SOURCE_DIR.exists():
        return changed

    for root, dirs, files in os.walk(SOURCE_DIR):
        for f in files:
            ext = os.path.splitext(f)[1].lower()
            if ext in VALID_EXTS:
                fp = (Path(root) / f).resolve()
                try:
                    rel = fp.relative_to(SOURCE_DIR.resolve())
                    sub_name = rel.parts[0] if len(rel.parts) > 1 else "General"
                except Exception:
                    sub_name = "General"

                if fp not in known_files:
                    changed.setdefault(sub_name, []).append(("NEW", f))
                else:
                    try:
                        mtime = fp.stat().st_mtime
                        meta_file = PROJECT_ROOT / "public" / "slides" / known_files[fp]["id"] / "meta.json"
                        if meta_file.exists():
                            with open(meta_file, "r", encoding="utf-8") as mf:
                                meta_data = json.load(mf)
                                if meta_data.get("mtime") != mtime:
                                    changed.setdefault(sub_name, []).append(("MODIFIED", f))
                    except Exception:
                        pass

    return changed

def run_command(cmd, step_name):
    print(f"\n--> {step_name}...", flush=True)
    res = subprocess.run(cmd, cwd=PROJECT_ROOT)
    if res.returncode != 0:
        print(f"[!] Warning: {step_name} exited with return code {res.returncode}", flush=True)
    return res.returncode

def main():
    os.system("cls" if os.name == "nt" else "clear")
    print("=" * 70, flush=True)
    print("       SFIT 5th Sem Study Slides Hub - 1-Click Sync", flush=True)
    print("=" * 70, flush=True)
    print(f"Source Folder:  {SOURCE_DIR}", flush=True)
    print(f"Study Hub Repo: https://github.com/KevinJolly2415/study-hub", flush=True)
    print(f"Live Website:   https://sfit-slides-hub.vercel.app\n", flush=True)

    subjects = get_subjects_on_disk()
    changed_dict = detect_changes()

    if changed_dict:
        print("[*] DETECTED RECENT CHANGES IN YOUR FOLDERS:", flush=True)
        for sname, items in changed_dict.items():
            file_summaries = [f"{status.lower()}: {fname}" for status, fname in items[:3]]
            if len(items) > 3:
                file_summaries.append(f"+{len(items)-3} more")
            print(f"    • {sname:10} -> {', '.join(file_summaries)}", flush=True)
        print("", flush=True)
        default_choice = "0"
    else:
        print("[i] All files on disk currently match the slide manifest.\n", flush=True)
        default_choice = "Q"

    print("OPTIONS:", flush=True)
    if changed_dict:
        print("  [0] Auto-Sync Detected Changes (Recommended)", flush=True)
    
    for idx, sname in enumerate(subjects, start=1):
        has_chg = " (Changes pending)" if sname in changed_dict else ""
        print(f"  [{idx}] {sname}{has_chg}", flush=True)

    print("  [A] Force Re-Sync ALL Subjects", flush=True)
    print("  [Q] Quit / Cancel\n", flush=True)

    prompt = f"Select an option [Default is {default_choice}]: "
    try:
        user_input = input(prompt).strip()
    except (KeyboardInterrupt, EOFError):
        print("\nAborted by user.")
        return

    if not user_input:
        user_input = default_choice

    user_input_upper = user_input.upper()

    if user_input_upper == "Q":
        print("\nExiting. No changes made.")
        return

    targets = []
    if user_input == "0" and changed_dict:
        targets = list(changed_dict.keys())
    elif user_input_upper == "A":
        targets = ["__ALL__"]
    elif user_input.isdigit():
        idx = int(user_input)
        if 1 <= idx <= len(subjects):
            targets = [subjects[idx - 1]]
        else:
            print(f"\n[!] Invalid selection: {user_input}")
            input("\nPress Enter to exit...")
            return
    else:
        matched = [s for s in subjects if s.upper() == user_input_upper or s.replace(" ", "").upper() == user_input_upper.replace(" ", "")]
        if matched:
            targets = [matched[0]]
        else:
            print(f"\n[!] Subject '{user_input}' not found.")
            input("\nPress Enter to exit...")
            return

    start_time = time.time()
    print("\n" + "=" * 70, flush=True)
    if targets == ["__ALL__"]:
        print("STARTING FULL SYNC FOR ALL SUBJECTS...", flush=True)
    else:
        print(f"STARTING SYNC FOR: {', '.join(targets)}...", flush=True)
    print("=" * 70, flush=True)

    python_exe = sys.executable

    # Step 1: Extraction & Text Layers
    if targets == ["__ALL__"]:
        run_command([python_exe, "extract_slides.py"], "Extracting Slides for All Subjects")
        run_command([python_exe, "extract_text_layers.py"], "Extracting Text Layers for All Subjects")
    else:
        for t in targets:
            run_command([python_exe, "extract_slides.py", "--subject", t], f"Extracting Slides for '{t}'")
            run_command([python_exe, "extract_text_layers.py", "--subject", t], f"Extracting Text Layers for '{t}'")

    # Step 2: Git Status Check
    print("\n--> Checking Git status...", flush=True)
    status_proc = subprocess.run(["git", "status", "--porcelain"], cwd=PROJECT_ROOT, capture_output=True, text=True)
    changes = status_proc.stdout.strip()

    if not changes:
        elapsed = round(time.time() - start_time, 1)
        print("\n" + "=" * 70, flush=True)
        print(f"[i] Extraction completed in {elapsed}s.")
        print("    Repository is already up to date. Nothing new to push to GitHub!")
        print("=" * 70, flush=True)
        input("\nPress Enter to finish...")
        return

    # Step 3: Git Add, Commit, Push
    timestamp = datetime.now().strftime("%d-%b %H:%M")
    sub_label = "All Subjects" if targets == ["__ALL__"] else ", ".join(targets)
    commit_msg = f"Auto-sync {sub_label} study notes ({timestamp})"

    run_command(["git", "add", "-A"], "Staging updated slides & documents (git add -A)")
    run_command(["git", "commit", "-m", commit_msg], f"Committing changes: '{commit_msg}'")
    push_code = run_command(["git", "push", "origin", "main"], "Pushing to GitHub (origin/main)")

    elapsed = round(time.time() - start_time, 1)
    print("\n" + "=" * 70, flush=True)
    if push_code == 0:
        print(f"SUCCESS: Synchronized & pushed in {elapsed}s!", flush=True)
        print("Vercel is now deploying the latest slides to your live site:", flush=True)
        print("  -> https://sfit-slides-hub.vercel.app", flush=True)
    else:
        print(f"[!] Warning: Extraction completed in {elapsed}s, but 'git push' failed.", flush=True)
        print("    Please check your internet connection or run 'git push origin main' manually.", flush=True)
    print("=" * 70, flush=True)

    input("\nPress Enter to finish...")

if __name__ == "__main__":
    main()
