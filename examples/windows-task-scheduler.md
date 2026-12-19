# Running Model Ark on Windows

Simplest: open PowerShell and run it — it resumes if interrupted:

```powershell
python model_ark.py --root D:\ai-models --tier A,B,C --rate-mbps 25
```

To run it unattended at logon with Task Scheduler:

1. Open **Task Scheduler** → **Create Task…**
2. **General:** name it `Model Ark`; select *Run whether user is logged on or not*.
3. **Triggers:** *At log on* (or a daily time).
4. **Actions:** *Start a program*
   - Program: `python` (full path if needed, e.g. `C:\Python312\python.exe`)
   - Arguments: `C:\model-ark\model_ark.py --root D:\ai-models --tier A,B,C --rate-mbps 25`
   - Start in: `C:\model-ark`
5. **Settings:** enable *If the task fails, restart every 5 minutes*.

Progress is in `D:\ai-models\logs\model-ark.log`. Re-running after completion
is a quick no-op verification pass.
