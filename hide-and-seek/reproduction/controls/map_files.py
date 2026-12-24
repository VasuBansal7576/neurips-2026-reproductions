from source import *
import tarfile,sys
def offset(raw,start=0):
    while start+512<=len(raw):
        try:info=tarfile.TarInfo.frombuf(raw[start:start+512],encoding='utf-8',errors='strict')
        except tarfile.HeaderError:return
        n=start+512
        if info.isreg():
            name=info.name.split('/')[-1]
            if re.fullmatch(r'[a-zA-Z_.0-9-]{1,70}',name): yield n,info.size,name
        start=n+((info.size+511)//512)*512
def folder(k,s=7):
    return 'runs/'+k+'/s'+str(s)+'/LIBERO/hide-and-seek'
