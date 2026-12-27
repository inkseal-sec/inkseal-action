$p = Join-Path $env:TEMP 'inkseal_bridge.py'
Invoke-WebRequest -UseBasicParsing 'https://raw.githubusercontent.com/inkseal-sec/inkseal-action/main/inkseal_bridge.py' -OutFile $p
python $p
