# Deployment Guide — GitHub & Streamlit Community Cloud

## 1. Prerequisites
- Git (`git --version`)
- A GitHub account
- A Streamlit Community Cloud account (free tier at https://share.streamlit.io)
- **Recommended Python version:** `3.13` (tested on `3.13.5`)

## 2. Cloud Configuration Summary
- **Repository name:** `Quantum-Tic-Tac-Toe`
- **Branch:** `main`
- **Main file path:** `app.py`
- **Theme config:** `.streamlit/config.toml` (automatically loaded by Streamlit Community Cloud)
- **Runtime dependencies:** `requirements.txt` (exact verified versions, `qiskit-aer` and `pytest` intentionally separated into `requirements-dev.txt` for leaner cloud builds)

## 3. Publishing to GitHub

1. Create a new empty repository named **`Quantum-Tic-Tac-Toe`** on GitHub (do **not** initialize with a README, license, or `.gitignore`).
   - Recommended description:
     > An interactive quantum Tic-Tac-Toe game powered by Qiskit, featuring superposition, entanglement, cycle detection, quantum measurement and a Streamlit gaming dashboard.
2. Add the remote and push the prepared local `main` branch (never share passwords or tokens in chat; use Git Credential Manager / browser sign-in or SSH):
   ```bash
   git remote add origin https://github.com/<your-username>/Quantum-Tic-Tac-Toe.git
   git branch -M main
   git push -u origin main
   ```

## 4. Deploying on Streamlit Community Cloud

1. Go to https://share.streamlit.io and sign in with GitHub.
2. Click **Create app** → **Yup, I have an app** (Deploy a public app from GitHub).
3. Fill in the deployment form:
   - **Repository:** `<your-username>/Quantum-Tic-Tac-Toe`
   - **Branch:** `main`
   - **Main file path:** `app.py`
4. Open **Advanced settings**:
   - **Python version:** Select `3.13` (recommended to match verified package wheels).
5. Click **Deploy!** and monitor the build logs.
   - Expected install time: ~60–120 seconds (`qiskit`, `streamlit`, `networkx`, `numpy`, `matplotlib`, `pylatexenc`).

## 5. Post-Deployment Cloud Verification Checklist
- [ ] App loads with dark futuristic theme and no Python tracebacks.
- [ ] Navigate all 6 pages: Home, Play Game, Quantum Lab, Game Analytics, How to Play, About Project.
- [ ] Play a Classical Mode win and restart.
- [ ] Play Quantum Mode 3-move cycle (`X(0,1)`, `O(1,2)`, `X(2,0)`) and confirm collapse + snapshot tabs.
- [ ] Run Bell-State (`1024` shots) inside Quantum Lab.
- [ ] Verify Game Analytics updates live and CSV/JSON downloads work.
- [ ] Check mobile responsiveness (~390px width).
- [ ] Update the **Live Demo** link in `README.md` with the verified public URL.

## 6. Troubleshooting Cloud Deployments
- **Wheel build errors on older Python:** Verify **Advanced settings → Python version** is set to `3.13` (matching `numpy==2.5.5`, `qiskit==2.6.3`, `matplotlib==3.11.2`).
- **Matplotlib font/backend errors:** `app.py` explicitly sets `matplotlib.use("Agg")` before rendering.
- **High memory usage:** Ensure `figure_to_png_bytes(..., close=True)` closes every figure and no large `StatevectorSampler` results are cached.
