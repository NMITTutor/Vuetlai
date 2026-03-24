"""
test_vueltai_full.py
=============================================================================
Vueltai End-to-End Power Test (v11.0)
-----------------------------------------------------------------------------
Features:
1. Multi-Project Isolation (Safety vs Physics).
2. Real Image Injection (Scans your specific folder).
3. Strict Content Validation (Fails on 'End of Lesson').
4. Visual Trigger Verification (Fails if no image shown).

Requirements: Server running, AWS Credentials active.
=============================================================================
"""
import requests
import json
import os
import glob
import time

# --- CONFIGURATION ---
BASE_URL = "http://localhost:8000"
# Your specific image source path
IMAGE_SOURCE_DIR = r"C:\Users\PC\cuda_test\onpoint\ImageToEdText\images from onpoint\images from onpoint"

# Project 1
PROJ_A = "AlphaSafety"
META_A = {"title": PROJ_A, "curator": "TestBot", "description": "Safety Protocols"}
# Project 2
PROJ_B = "BetaPhysics"
META_B = {"title": PROJ_B, "curator": "TestBot", "description": "Quantum Mechanics"}

# Colors
GREEN, RED, CYAN, YELLOW, RESET, BOLD = "\033[92m", "\033[91m", "\033[96m", "\033[93m", "\033[0m", "\033[1m"

def log(step, msg, status):
    if status == "PASS":
        print(f"[{GREEN}PASS{RESET}] {BOLD}{step:20}{RESET}: {msg}")
        return True
    elif status == "FAIL":
        print(f"[{RED}FAIL{RESET}] {BOLD}{step:20}{RESET}: {msg}")
        return False
    else:
        print(f"[{YELLOW}WARN{RESET}] {BOLD}{step:20}{RESET}: {msg}")
        return True

def get_real_images(count=4):
    """Finds real images or generates dummies if folder is empty."""
    images = []
    if os.path.exists(IMAGE_SOURCE_DIR):
        types = ('*.png', '*.jpg', '*.jpeg')
        for t in types:
            images.extend(glob.glob(os.path.join(IMAGE_SOURCE_DIR, t)))
    
    # Fill with dummies if not enough
    if len(images) < count:
        print(f"{YELLOW}>>> Note: Generating {count - len(images)} dummy images...{RESET}")
        for i in range(len(images), count):
            fname = f"dummy_{i}.png"
            with open(fname, "wb") as f:
                f.write(b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82')
            images.append(os.path.abspath(fname))
    
    return images[:count]

def setup_project(name, meta, images):
    print(f"\n{CYAN}>>> SETUP: {name}{RESET}")
    
    # 1. Create Flip
    try:
        r = requests.post(f"{BASE_URL}/call/update_project_meta", json={"data": [meta]})
        if r.json()['data'][1]['status'] != 'success':
            return log(name, "Creation Failed", "FAIL")
    except: return log(name, "Connection Error", "FAIL")

    # 2. Upload & Curate
    # Using 'with' block context managers for safety
    files_payload = []
    file_handles = []
    
    try:
        for img_path in images:
            fh = open(img_path, 'rb')
            file_handles.append(fh)
            files_payload.append(('files', (os.path.basename(img_path), fh, 'image/png')))

        # Upload
        r_up = requests.post(f"{BASE_URL}/upload_api", files=files_payload)
        if r_up.status_code != 200: return log(name, "Upload Failed", "FAIL")

        # Trigger Ingest (Real Nova Lite Analysis)
        print(f"    ...Agentic Curation in progress (AWS Bedrock)...")
        start = time.time()
        r_ing = requests.post(f"{BASE_URL}/call/trigger_ingest", json={"data": [f"{name}.png"]})
        dur = round(time.time() - start, 2)
        
        res = r_ing.json().get('data', [None, {}])[1]
        if res.get('status') == 'success':
            return log(name, f"Ingested {len(images)} artifacts in {dur}s", "PASS")
        else:
            return log(name, f"Curation Failed: {res}", "FAIL")
            
    finally:
        for fh in file_handles: fh.close()

def test_learner(proj_name):
    print(f"\n{CYAN}>>> LEARNER: Entering {proj_name}{RESET}")
    
    # 1. Load Project (Context Switch)
    r = requests.post(f"{BASE_URL}/call/load_project", json={"data": [{"filename": f"{proj_name}.png"}]})
    data = r.json().get('data', [None, {}])[1]
    if data.get('status') != 'success': return log("Loader", "Failed to load flip", "FAIL")
    
    # 2. Interaction Loop
    scenarios = [
        ("What is this lesson about?", False), # Expect Text
        ("Show me the diagram", True),         # Expect Visual
        ("Explain the details", False)         # Expect Text
    ]
    
    success = True
    
    for prompt, expect_visual in scenarios:
        r = requests.post(f"{BASE_URL}/call/chat_json", json={"data": [{"text": prompt}, None, []]})
        chat = r.json().get('data', [None, None, {}])[2]
        
        reply = chat.get('reply', '').strip()
        visual = chat.get('visual', '')
        
        # STRICT CHECK 1: Content
        if not reply or "End of Lesson" in reply:
            print(f"    User: {prompt}")
            print(f"    AI:   {RED}{reply} (CONTENT FAILURE){RESET}")
            success = False
            continue

        # STRICT CHECK 2: Visuals
        vis_status = ""
        if expect_visual:
            if "img src" in visual:
                vis_status = f"{GREEN}[VISUAL OK]{RESET}"
            else:
                vis_status = f"{RED}[MISSING VISUAL]{RESET}"
                success = False
        
        print(f"    User: {prompt}")
        print(f"    AI:   {reply[:60]}... {vis_status}")

    if success:
        return log("Interaction", "All checks passed", "PASS")
    else:
        return log("Interaction", "Content or Visual check failed", "FAIL")

def run_suite():
    print(f"{BOLD}=== VUELTAI POWER TEST ==={RESET}")
    
    # Get Images
    imgs = get_real_images(4)
    imgs_a = imgs[:2]
    imgs_b = imgs[2:]
    
    results = []
    
    # Run Flow
    results.append(setup_project(PROJ_A, META_A, imgs_a))
    results.append(setup_project(PROJ_B, META_B, imgs_b))
    
    # Verify Global Registry
    r = requests.post(f"{BASE_URL}/call/list_projects", json={"data":[]})
    files = [x['filename'] for x in r.json()['data'][0]]
    if f"{PROJ_A}.png" in files and f"{PROJ_B}.png" in files:
        results.append(log("Registry", "Both Flips found", "PASS"))
    else:
        results.append(log("Registry", "Missing Flips", "FAIL"))

    # Test Learners
    results.append(test_learner(PROJ_A))
    results.append(test_learner(PROJ_B))
    
    # Cleanup Dummies
    if "dummy_" in imgs[0]:
        for i in imgs: 
            if os.path.exists(i): os.remove(i)

    print(f"\n{BOLD}FINAL: {results.count(True)}/{len(results)} Passed{RESET}")

if __name__ == "__main__":
    run_suite()