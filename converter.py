"""Convert structured Bible EPUBs or reference-labelled PDF/EPUB text."""
import argparse, json, re, zipfile, posixpath
from pathlib import Path
from bs4 import BeautifulSoup
from audio_generator import CODES, NAMES, load

DIGITS = str.maketrans('٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹','01234567890123456789')

def epub_documents(path):
    with zipfile.ZipFile(path) as z:
        container=BeautifulSoup(z.read('META-INF/container.xml'),'xml')
        opf=container.find('rootfile')['full-path']
        package=BeautifulSoup(z.read(opf),'xml')
        manifest={x['id']:x['href'] for x in package.find_all('item')}
        from urllib.parse import unquote
        for item in package.find_all('itemref'):
            name=posixpath.normpath(posixpath.join(posixpath.dirname(opf),unquote(manifest[item['idref']])))
            yield name, BeautifulSoup(z.read(name),'html.parser')

def structured_epub(path):
    result={}
    for name,soup in epub_documents(path):
        code=Path(name).stem.upper()
        if code not in CODES: continue
        book=NAMES[CODES.index(code)]
        for tag in soup.select('.tnav, .s, .mt, .psalmlabel, .c, .footnote, .f, .xref, script, style'): tag.decompose()
        current=None; parts=[]
        def flush():
            if current:
                c,v=current; text=' '.join(' '.join(parts).split())
                if not text: raise ValueError(f'Empty verse: {book} {c}:{v}')
                verses=result.setdefault(book,{}).setdefault(c,{})
                if v in verses: raise ValueError(f'Duplicate verse: {book} {c}:{v}')
                verses[v]=text
        from bs4 import NavigableString, Tag
        for node in (soup.select_one('.main') or soup.body or soup).descendants:
            if isinstance(node,Tag) and 'verse' in node.get('class',[]):
                flush(); parts=[]
                m=re.search(r'(\d+)_(\d+)(?:-\d+)?$',node.get('id','').replace('\u200f',''))
                if not m: raise ValueError('Unsupported verse marker')
                current=m.groups()
            elif isinstance(node,NavigableString) and current and not node.find_parent(class_='verse'):
                parts.append(str(node))
        flush()
    return result

def extract_text(path):
    if path.suffix.lower()=='.pdf':
        import pymupdf
        with pymupdf.open(path) as doc: return '\n'.join(p.get_text() for p in doc)
    if path.suffix.lower()=='.epub':
        return '\n'.join((s.body or s).get_text('\n') for _,s in epub_documents(path))
    return path.read_text(encoding='utf-8-sig')

def parse_lines(text, pattern):
    regex=re.compile(pattern); result={}; current=None
    for line in text.splitlines():
        line=line.strip()
        if not line: continue
        # Normalize digits for matching only; preserve verse text from original line.
        m=regex.fullmatch(line.translate(DIGITS))
        if m:
            b,c,v=(m.group(k) for k in ('book','chapter','verse'))
            c,v=str(int(c)),str(int(v)); verses=result.setdefault(b.strip(),{}).setdefault(c,{})
            if v in verses: raise ValueError(f'Duplicate reference: {b} {c}:{v}')
            verses[v]=line[m.start('text'):m.end('text')].strip(); current=(verses,v)
        elif current: current[0][current[1]]+=' '+line
    if not result: raise ValueError('No verse references matched. Export text and edit it or customize the pattern.')
    return result

DEFAULT=r'(?P<book>.+?)\s+(?P<chapter>\d+)\s*[:：]\s*(?P<verse>\d+)\s+(?P<text>.+)'
def convert(source,dest,mode='auto',pattern=DEFAULT):
    source,dest=Path(source),Path(dest)
    data=structured_epub(source) if mode=='auto' and source.suffix.lower()=='.epub' else {}
    if not data: data=parse_lines(extract_text(source),pattern)
    dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists(): raise FileExistsError(f'Output already exists: {dest}')
    dest.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    load(dest)
    return f'{len(data)} books, {sum(map(len,data.values()))} chapters, {sum(len(v) for b in data.values() for v in b.values())} verses. Review against source.'

def gui():
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    import threading
    root=tk.Tk(); root.title('Arabic Bible converter'); root.geometry('720x340')
    src=tk.StringVar(); dst=tk.StringVar(); mode=tk.StringVar(value='auto'); pattern=tk.StringVar(value=DEFAULT); status=tk.StringVar(value='Choose a source and output file.')
    def pick():
        p=filedialog.askopenfilename(filetypes=[('Bible files','*.pdf *.epub *.txt')]);
        if p: src.set(p); dst.set(str(Path(p).with_suffix('.json')))
    def save():
        p=filedialog.asksaveasfilename(defaultextension='.json');
        if p: dst.set(p)
    for label,var,action in [('Source',src,pick),('Output JSON',dst,save)]:
        ttk.Label(root,text=label).pack(anchor='w'); row=ttk.Frame(root); row.pack(fill='x'); ttk.Entry(row,textvariable=var).pack(side='left',fill='x',expand=True); ttk.Button(row,text='Browse',command=action).pack(side='right')
    ttk.Combobox(root,textvariable=mode,values=['auto','references'],state='readonly').pack(fill='x'); ttk.Label(root,text='Reference pattern (advanced)').pack(anchor='w'); ttk.Entry(root,textvariable=pattern).pack(fill='x')
    import queue
    q=queue.Queue()
    def run(export=False):
        args=(src.get(),dst.get(),mode.get(),pattern.get()); button.configure(state='disabled'); export_button.configure(state='disabled'); status.set('Working…')
        def worker():
            try:
                if export:
                    target=Path(args[1]).with_suffix('.txt');
                    with target.open('x',encoding='utf-8') as f: f.write(extract_text(Path(args[0])))
                    q.put(f'Exported {target}')
                else: q.put(convert(*args))
            except Exception as e: q.put(f'Error: {e}')
        threading.Thread(target=worker,daemon=True).start()
    def poll():
        if not q.empty(): status.set(q.get()); button.configure(state='normal'); export_button.configure(state='normal')
        root.after(100,poll)
    button=ttk.Button(root,text='Convert to JSON',command=run); button.pack(pady=8); export_button=ttk.Button(root,text='Export raw text',command=lambda:run(True)); export_button.pack(); ttk.Label(root,textvariable=status,wraplength=680).pack(); poll(); root.mainloop()

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('source',nargs='?'); p.add_argument('output',nargs='?'); p.add_argument('--mode',choices=['auto','references'],default='auto'); p.add_argument('--pattern',default=DEFAULT); p.add_argument('--extract-text',action='store_true'); a=p.parse_args()
    if not a.source: gui()
    elif not a.output: p.error('Specify output path')
    elif a.extract_text:
        with open(a.output,'x',encoding='utf-8') as f: f.write(extract_text(Path(a.source)))
    else: print(convert(a.source,a.output,a.mode,a.pattern))
