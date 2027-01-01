# Builds the frozen backend executable shipped under desktop/resources/backend.
from PyInstaller.building.build_main import Analysis, COLLECT, EXE, PYZ

a = Analysis(
    ["frozen-entry.py"],
    pathex=["src"],
    hiddenimports=[
        "uvicorn.lifespan.off",
        "uvicorn.lifespan.on",
        "uvicorn.loops.asyncio",
        "uvicorn.loops.auto",
        "uvicorn.protocols.http.auto",
        "uvicorn.protocols.http.h11_impl",
        "uvicorn.protocols.http.httptools_impl",
    ],
    excludes=["tkinter", "pytest"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    exclude_binaries=True,
    name="sync-app-backend",
    console=True,
)
COLLECT(exe, a.binaries, a.datas, name="sync-app-backend")
