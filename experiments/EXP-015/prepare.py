from pathlib import Path
from pypdf import PdfReader, PdfWriter
import hashlib,subprocess,sys
def main(source,dest):
    source=Path(source);dest=Path(dest);dest.mkdir(parents=True,exist_ok=True)
    assert hashlib.sha256(source.read_bytes()).hexdigest()=='39c7001d8ceaa773c8feffc0b80d18f062174dc945abb223e211b7fbb9815f42'
    r=PdfReader(source)
    for i in [4,5,6]:
        w=PdfWriter();w.add_page(r.pages[i])
        out=dest/f'table-{i+1}'
        w.write(out.with_suffix('.pdf'))
        subprocess.run(['pdftoppm','-png','-r','170','-singlefile',str(out.with_suffix('.pdf')),str(out)],check=True)
        print(out.with_suffix('.png'),hashlib.sha256(out.with_suffix('.png').read_bytes()).hexdigest())
if __name__=='__main__':main(*sys.argv[1:])
