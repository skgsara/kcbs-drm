"""Install the pinned public EnCodec CPU dependencies in ignored research storage."""
from pathlib import Path
from shutil import copyfileobj
import subprocess
import sys
from tempfile import NamedTemporaryFile
from urllib.request import Request, urlopen

from codec import CHECKPOINT, CONFIG, DEPS, digest

REVISION = 'c1dbe2ae3f1de713481a3b3e7c47f357092ee040'
FILES = {
    'model.safetensors': CHECKPOINT, 'config.json': CONFIG,
    'README.md': 'a39054887b1633f5c0fdd561eade184900044f61e34b03e9af742b208a548251',
    'preprocessor_config.json': 'fcb3805e597e786d4067706e602f6688524640f8d3396790e2e09b5942fcbdfb',
}
PACKAGES = ('transformers==4.48.3', 'safetensors==0.5.3', 'huggingface-hub==0.28.1',
            'tokenizers==0.21.0', 'tqdm==4.67.1', 'filelock==3.17.0', 'fsspec==2025.2.0',
            'jinja2==3.1.5', 'networkx==3.4.2', 'regex==2024.11.6', 'requests==2.32.4',
            'urllib3==2.3.0', 'idna==3.10', 'charset-normalizer==3.4.1',
            'certifi==2025.1.31', 'markupsafe==3.0.2')


def run():
    DEPS.mkdir(parents=True, exist_ok=True)
    base = f'https://huggingface.co/facebook/encodec_24khz/resolve/{REVISION}'
    for name, pin in FILES.items():
        dst = DEPS / name
        if dst.is_file() and digest(dst) == pin:
            continue
        with NamedTemporaryFile(dir=DEPS, delete=False) as tmp:
            temp = Path(tmp.name)
            try:
                with urlopen(Request(f'{base}/{name}?download=true'), timeout=120) as response:
                    copyfileobj(response, tmp)
                tmp.flush()
                if digest(temp) != pin:
                    raise ValueError(f'Unexpected {name} hash')
                temp.replace(dst)
            finally:
                temp.unlink(missing_ok=True)
    pip = [sys.executable, '-m', 'pip', 'install', '--no-deps', '--disable-pip-version-check']
    if not (DEPS / 'python/torch-2.5.1+cpu.dist-info/RECORD').exists():
        subprocess.run(pip + ['--index-url', 'https://download.pytorch.org/whl/cpu',
                       '--target', str(DEPS / 'python'), 'torch==2.5.1+cpu'], check=True)
    installed = {record.parent.name.lower() for record in (DEPS / 'hf').glob('*.dist-info/RECORD')}
    if any(package.replace('-', '_').replace('==', '-') + '.dist-info' not in installed
           for package in PACKAGES):
        subprocess.run(pip + ['--index-url', 'https://pypi.org/simple',
                       '--target', str(DEPS / 'hf'), *PACKAGES], check=True)


if __name__ == '__main__':
    run()
