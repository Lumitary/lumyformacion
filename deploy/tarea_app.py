"""Crea (o vuelve a crear) la tarea programada «App» de una app del servidor, SIN el límite de 3 días.

schtasks /Create /SC ONSTART pone por defecto «Detener la tarea si se ejecuta más de 3 días» (ExecutionTimeLimit PT72H):
a las 72 h Windows mata el bucle run_app.bat y la app, y se queda caída (incidente del 21/11/2026). Por eso la tarea se
crea desde un XML con ExecutionTimeLimit PT0S (sin límite), al arrancar el equipo (+1 min) y relanzándose si falla.

Lo usa install-tasks.bat (como administrador):
    py -3 deploy\\tarea_app.py "\\Zanarkand\\<App>\\App" "<ruta>\\deploy\\run_app.bat" [solo-sesion]
Pide la contraseña de Windows igual que el resto de tareas (/RP *). Código de salida: el de schtasks."""
import ntpath
import os
import subprocess
import sys
import tempfile
from xml.sax.saxutils import escape

XML = """<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>{desc}</Description>
  </RegistrationInfo>
  <Triggers>
    <BootTrigger>
      <Enabled>true</Enabled>
      <Delay>PT1M</Delay>
    </BootTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">
      <UserId>{user}</UserId>
      <LogonType>{logon}</LogonType>
      <RunLevel>HighestAvailable</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <AllowHardTerminate>true</AllowHardTerminate>
    <StartWhenAvailable>true</StartWhenAvailable>
    <RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>
    <IdleSettings>
      <StopOnIdleEnd>false</StopOnIdleEnd>
      <RestartOnIdle>false</RestartOnIdle>
    </IdleSettings>
    <AllowStartOnDemand>true</AllowStartOnDemand>
    <Enabled>true</Enabled>
    <Hidden>false</Hidden>
    <RunOnlyIfIdle>false</RunOnlyIfIdle>
    <WakeToRun>false</WakeToRun>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
    <Priority>7</Priority>
    <RestartOnFailure>
      <Interval>PT1M</Interval>
      <Count>3</Count>
    </RestartOnFailure>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>{command}</Command>
      <WorkingDirectory>{workdir}</WorkingDirectory>
    </Exec>
  </Actions>
</Task>
"""


def task_xml(command: str, user: str, interactive: bool = False) -> str:
    workdir = ntpath.dirname(ntpath.dirname(command))      # la carpeta del proyecto (padre de deploy)
    return XML.format(desc="Bucle de la app: arranca al iniciar el equipo y la relanza si se cae. Sin límite de tiempo.",
                      user=escape(user), logon="InteractiveToken" if interactive else "Password",
                      command=escape(command), workdir=escape(workdir))


def main(argv) -> int:
    if len(argv) < 3:
        print(__doc__)
        return 2
    name, command = argv[1], argv[2]
    interactive = len(argv) > 3 and argv[3].lower() == "solo-sesion"
    user = f"{os.environ.get('USERDOMAIN', '')}\\{os.environ.get('USERNAME', '')}"
    fd, path = tempfile.mkstemp(suffix=".xml")
    os.close(fd)
    try:
        with open(path, "w", encoding="utf-16") as f:       # schtasks /XML quiere UTF-16 con BOM
            f.write(task_xml(command, user, interactive))
        args = ["schtasks", "/Create", "/F", "/TN", name, "/XML", path]
        if not interactive:
            args += ["/RU", user, "/RP", "*"]
        return subprocess.run(args).returncode
    finally:
        os.remove(path)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
