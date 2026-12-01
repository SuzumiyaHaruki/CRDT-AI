param([string[]]$PythonArgs)
$launchInfo = New-Object System.Diagnostics.ProcessStartInfo
$launchInfo.FileName = 'C:\Users\23359\AppData\Local\Programs\Python\Python313\python.exe'
foreach ($argument in $PythonArgs) {
    if ($argument -match '[\s"]') { throw 'This launcher accepts whitespace-free arguments only.' }
}
$launchInfo.Arguments = $PythonArgs -join ' '
$launchInfo.WorkingDirectory = 'C:\Users\23359\Desktop\CRDT\workspace\stage_3'
$launchInfo.UseShellExecute = $false
$launchInfo.CreateNoWindow = $true
$launchInfo.RedirectStandardOutput = $true
$launchInfo.RedirectStandardError = $true
$launchProcess = [System.Diagnostics.Process]::Start($launchInfo)
$launchStdout = $launchProcess.StandardOutput.ReadToEndAsync()
$launchStderr = $launchProcess.StandardError.ReadToEndAsync()
$launchProcess.WaitForExit()
$launchStdout.Result
$launchStderr.Result
if ($launchProcess.ExitCode -ne 0) { throw "Python exited with code $($launchProcess.ExitCode)." }
