# Run the real-model benchmark with a local Ollama model (Windows PowerShell).
#
#   .\scripts\run_live_benchmark.ps1                       # qwen2.5-coder:7b, 1 repeat
#   .\scripts\run_live_benchmark.ps1 -Model qwen2.5-coder:3b -Repeats 3
#   .\scripts\run_live_benchmark.ps1 -Quick                # 5 tasks, for a first try
#
# Safe to stop with Ctrl+C and start again: finished runs are kept and skipped.
param(
    [string]$Model = "qwen2.5-coder:7b",
    [int]$Repeats = 1,
    [switch]$Quick
)
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

$slug = $Model -replace "[:/]", "-"
$out = "results/runs/ollama-$slug"
$taskArgs = @()
if ($Quick) {
    $taskArgs = @("--tasks", "temperature,discount,parse_duration,washer_fsm,error_log")
    $out = "$out-quick"
}
$sandbox = "local"
if (Get-Command docker -ErrorAction SilentlyContinue) {  # without this check a missing Docker stops the script
    docker image inspect tdd-agent-runner:local *> $null
    if ($LASTEXITCODE -eq 0) { $sandbox = "docker" }
}

Write-Host "== 1/4 Checking Ollama, the model and the benchmark lock"
tdd-agent doctor --model $Model
if ($LASTEXITCODE -ne 0) { Write-Host "Fix the items above, then run this script again."; exit 1 }
Write-Host "   sandbox: $sandbox"

Write-Host "== 2/4 Workflows A, B and C (the agent sees acceptance-test failures)"
tdd-agent bench --backend ollama --model $Model --workflows A,B,C --repeats $Repeats --sandbox $sandbox --out $out @taskArgs
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "== 3/4 Workflows B and C held out (the agent only sees its own tests)"
tdd-agent bench --backend ollama --model $Model --workflows B,C --feedback heldout --repeats $Repeats --sandbox $sandbox --out $out @taskArgs
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "== 4/4 Test Designer: how many broken references do the model's tests catch?"
tdd-agent eval-tests --backend ollama --model $Model --out "$out/test_designer_eval.json" @taskArgs
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

tdd-agent report $out | Out-Null
$zip = "results/live-results-$slug.zip"
if (Test-Path $zip) { Remove-Item $zip }
Compress-Archive -Path $out -DestinationPath $zip
Write-Host "Done. Open $out/report.html, and send $zip back so the README can be updated."
