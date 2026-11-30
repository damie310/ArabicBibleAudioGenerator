import argparse, asyncio, json, subprocess
from pathlib import Path
import xml.etree.ElementTree as ET

CODES='GEN EXO LEV NUM DEU JOS JDG RUT 1SA 2SA 1KI 2KI 1CH 2CH EZR NEH EST JOB PSA PRO ECC SNG ISA JER LAM EZK DAN HOS JOL AMO OBA JON MIC NAM HAB ZEP HAG ZEC MAL MAT MRK LUK JHN ACT ROM 1CO 2CO GAL EPH PHP COL 1TH 2TH 1TI 2TI TIT PHM HEB JAS 1PE 2PE 1JN 2JN 3JN JUD REV'.split()
NAMES='Genesis|Exodus|Leviticus|Numbers|Deuteronomy|Joshua|Judges|Ruth|1 Samuel|2 Samuel|1 Kings|2 Kings|1 Chronicles|2 Chronicles|Ezra|Nehemiah|Esther|Job|Psalms|Proverbs|Ecclesiastes|Song of Songs|Isaiah|Jeremiah|Lamentations|Ezekiel|Daniel|Hosea|Joel|Amos|Obadiah|Jonah|Micah|Nahum|Habakkuk|Zephaniah|Haggai|Zechariah|Malachi|Matthew|Mark|Luke|John|Acts|Romans|1 Corinthians|2 Corinthians|Galatians|Ephesians|Philippians|Colossians|1 Thessalonians|2 Thessalonians|1 Timothy|2 Timothy|Titus|Philemon|Hebrews|James|1 Peter|2 Peter|1 John|2 John|3 John|Jude|Revelation'.split('|')

def load(path):
    with open(path, encoding='utf-8-sig') as f:
        data = json.load(f)
    if not isinstance(data, dict) or not data:
        raise ValueError('Expected a JSON object containing Bible books')
    books = {}
    for name, chapters in data.items():
        if not name.strip() or any(c in name for c in '<>:"/\\|?*') or name in (".", "..") or name.endswith((".", " ")): raise ValueError(f"Unsafe book name: {name}")
        books[name] = {}
        for n, verses in sorted(chapters.items(), key=lambda item: int(item[0])):
            text = ' '.join(verses[v] for v in sorted(verses, key=int)) if isinstance(verses, dict) else verses
            if not isinstance(text, str) or not text.strip():
                raise ValueError(f'Empty or invalid chapter: {name} {n}')
            books[name][int(n)] = text
    return books

def book_folder(out, name, books, log):
    order = NAMES if all(b in NAMES for b in books) else list(books)
    root = Path(out)
    folder = root / f'{order.index(name)+1:02d} - {name}'
    legacy = root / name
    if legacy.is_dir() and not folder.exists():
        legacy.rename(folder)
        log(f'Migrated: {legacy} -> {folder}')
    folder.mkdir(parents=True, exist_ok=True)
    return folder

async def generate(books,book,chapter,voice,speed,out,log):
    generated=skipped=0
    for name, chapters in books.items():
        if book!='All books' and name not in ([book] if isinstance(book,str) else book): continue
        for n, text in chapters.items():
            if chapter and n!=chapter: continue
            folder=book_folder(out,name,books,log)
            dest=folder/f'{name}_{n:03}.mp3'; temp=dest.with_suffix('.part')
            if dest.is_file() and dest.stat().st_size:
                skipped+=1; log(f'Skipping existing: {dest}'); continue
            legacy=Path(out)/name/dest.name
            if legacy.is_file() and legacy.stat().st_size:
                legacy.replace(dest)
                skipped+=1; log(f'Migrated existing: {dest}'); continue
            import edge_tts
            for attempt in range(3):
                try:
                    log(f'Generating {name} {n}...')
                    await edge_tts.Communicate(text,voice,rate=f'{round((speed-1)*100):+d}%').save(str(temp))
                    if not temp.stat().st_size: raise RuntimeError('Empty audio')
                    temp.replace(dest); generated+=1; break
                except Exception as e:
                    temp.unlink(missing_ok=True)
                    if attempt==2: raise
                    log(f'Retrying: {e}'); await asyncio.sleep(5*(attempt+1))
    log(f'Finished. Generated: {generated}; skipped: {skipped}.')

def build_command(json, book, chapter, voice, speed, output):
    # Windows command line quoting, including paths and multiword book names.
    argv = ['python', str(Path(__file__).resolve()), '--json', str(Path(json).resolve()),
            ]
    for name in (['all'] if book=='All books' else ([book] if isinstance(book,str) else book)):
        argv += ['--book', name]
    if chapter != 'All chapters' and book != 'All books':
        argv += ['--chapter', str(int(chapter))]
    argv += ['--voice', voice, '--speed', str(float(speed)), '--output', str(Path(output).resolve())]
    return subprocess.list2cmdline(argv)

def gui(books,args,root=None):
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    import threading, queue
    root=root or tk.Tk(); root.title('Arabic Bible Audio Generator'); root.geometry('760x790'); root.minsize(560,700)
    frame=ttk.Frame(root,padding=16); frame.pack(fill='both',expand=True)
    mode=tk.StringVar(value='Single book'); chapter=tk.StringVar(value='All chapters'); voice=tk.StringVar(value=args.voice); speed=tk.StringVar(value=str(args.speed)); out=tk.StringVar(value=args.output)
    ttk.Label(frame,text='Selection mode').pack(anchor='w')
    modes=ttk.Frame(frame); modes.pack(fill='x')
    for m in ('Single book','Multiple books','Whole Bible'):
        ttk.Radiobutton(modes,text=m,value=m,variable=mode).pack(side='left',padx=5)
    picker=ttk.Frame(frame); picker.pack(fill='x')
    listing=tk.Listbox(picker,height=7,selectmode='browse',exportselection=False)
    scroll=ttk.Scrollbar(picker,command=listing.yview); listing.configure(yscrollcommand=scroll.set)
    scroll.pack(side='right',fill='y'); listing.pack(side='left',fill='both',expand=True)
    for name in books: listing.insert('end',name)
    listing.selection_set(0)
    hint=ttk.Label(frame,text='Choose one book.'); hint.pack(anchor='w')
    ttk.Label(frame,text='Chapter').pack(anchor='w')
    chapter_box=ttk.Combobox(frame,textvariable=chapter,state='readonly'); chapter_box.pack(fill='x')
    ttk.Label(frame,text='Voice').pack(anchor='w')
    ttk.Combobox(frame,textvariable=voice,values=['ar-SA-HamedNeural','ar-SA-ZariyahNeural','ar-EG-ShakirNeural','ar-EG-SalmaNeural'],state='readonly').pack(fill='x')
    def selected():
        if mode.get()=='Whole Bible': return 'All books'
        names=[listing.get(i) for i in listing.curselection()]
        if not names: raise ValueError('Select at least one book')
        return names[0] if mode.get()=='Single book' else names
    def refresh(*_):
        chapter.set('All chapters')
        indices=listing.curselection()
        single=mode.get()=='Single book' and bool(indices)
        chapter_box.configure(state='readonly' if single else 'disabled',values=['All chapters']+(list(map(str,books[listing.get(indices[0])])) if single else []))
        update_command()
    def change_mode(*_):
        listing.configure(state='normal',selectmode='multiple' if mode.get()=='Multiple books' else 'browse')
        if mode.get()=='Single book':
            indices=listing.curselection(); listing.selection_clear(0,'end'); listing.selection_set(indices[0] if indices else 0)
        if mode.get()=='Whole Bible': listing.configure(state='disabled')
        hint.configure(text={'Single book':'Choose one book.','Multiple books':'Click each desired book to select or deselect it.','Whole Bible':'All books in the JSON will be generated.'}[mode.get()])
        refresh()
    ttk.Label(frame,text='Speed (0.80 = 80%)').pack(anchor='w'); ttk.Entry(frame,textvariable=speed).pack(fill='x')
    ttk.Label(frame,text='Output folder').pack(anchor='w'); ttk.Entry(frame,textvariable=out).pack(fill='x')
    def browse():
        p=filedialog.askdirectory();
        if p: out.set(p)
    ttk.Button(frame,text='Browse',command=browse).pack(anchor='w')
    ttk.Label(frame,text='Generated command (Windows)').pack(anchor='w',pady=(8,0))
    command=tk.StringVar()
    ttk.Entry(frame,textvariable=command,state='readonly').pack(fill='x')
    def update_command(*_):
        try:
            s=float(speed.get())
            if not .5<=s<=2 or not out.get().strip(): raise ValueError()
            command.set(build_command(args.json,selected(),chapter.get(),voice.get(),s,out.get()))
            copy_button.configure(state='normal')
        except (ValueError, OSError):
            command.set('Select books and enter valid speed and output folder.')
            copy_button.configure(state='disabled')
    def copy_command():
        root.clipboard_clear(); root.clipboard_append(command.get())
        copy_button.configure(text='Copied!')
        root.after(1500,lambda: copy_button.configure(text='Copy command'))
    copy_button=ttk.Button(frame,text='Copy command',command=copy_command)
    copy_button.pack(anchor='w',pady=(4,8))
    for var in (chapter,voice,speed,out): var.trace_add('write',update_command)
    mode.trace_add('write',change_mode)
    listing.bind('<<ListboxSelect>>',refresh)
    refresh()
    status=tk.Text(frame,height=6); status.pack(fill='both',expand=True); q=queue.Queue()
    def poll():
        while not q.empty():
            msg=q.get()
            if msg is None: start.configure(state='normal')
            else: status.insert('end',msg+'\n'); status.see('end')
        root.after(150,poll)
    def run():
        try:
            s=float(speed.get()); assert .5<=s<=2 and out.get().strip()
            vals=(books,selected(),None if chapter.get()=='All chapters' else int(chapter.get()),voice.get(),s,out.get(),q.put)
        except Exception: messagebox.showerror('Invalid settings','Select books, an output folder, and a speed between 0.5 and 2.0'); return
        start.configure(state='disabled')
        def worker():
            try: asyncio.run(generate(*vals))
            except Exception as e: q.put(f'Error: {e}')
            finally: q.put(None)
        threading.Thread(target=worker,daemon=True).start()
    start=ttk.Button(frame,text='Generate audio',command=run); start.pack(); poll();
    if not getattr(root, "_startup_loop", False): root.mainloop()

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--json',default=None); p.add_argument('--book',action='append'); p.add_argument('--chapter',type=int); p.add_argument('--voice',default='ar-SA-HamedNeural'); p.add_argument('--speed',type=float,default=.8); p.add_argument('--output',default=None); p.add_argument('--list',action='store_true'); a=p.parse_args()
    if not a.list and not a.book:
        import tkinter as tk
        from tkinter import ttk, filedialog, messagebox
        root=tk.Tk(); root.title('Arabic Bible — Loading'); root.geometry('500x160')
        label=ttk.Label(root,text='Loading Arabic Bible…',padding=24); label.pack()
        def startup():
            try:
                if not a.json or not Path(a.json).is_file():
                    chosen=filedialog.askopenfilename(parent=root,title='Select Bible JSON',filetypes=[('JSON files','*.json')])
                    if not chosen: root.destroy(); return
                    a.json=chosen
                books=load(a.json)
                a.output=a.output or str(Path(__file__).parent / 'audio' / Path(a.json).stem)
                label.destroy()
                gui(books,a,root)
            except Exception as exc:
                messagebox.showerror('Startup error',str(exc),parent=root); root.destroy()
        root._startup_loop=True; root.after(100,startup); root.mainloop(); raise SystemExit(0)
    if not a.json: p.error('--json is required in command-line mode')
    a.output=a.output or str(Path(__file__).parent / 'audio' / Path(a.json).stem)
    books=load(a.json)
    if a.list:
        for name,ch in books.items(): print(name,len(ch))
    elif a.book:
        if any(x.lower()=='all' for x in a.book):
            name='All books'
        else:
            name=[next((n for n in books if n.lower()==x.lower()),None) for x in a.book]
            if None in name: p.error('Unknown book; use --list')
        if a.chapter is not None and (name=='All books' or len(name)!=1 or a.chapter not in books[name[0]]): p.error('Select a valid chapter in a single book')
        if not .5<=a.speed<=2: p.error('Speed must be 0.5 to 2.0')
        asyncio.run(generate(books,name,a.chapter,a.voice,a.speed,a.output,print))
    else: gui(books,a)
