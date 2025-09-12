# -*- coding: utf-8 -*-
"""
Created on Tue Jun 10 17:35:03 2014
configuration and settingsutilities
@author: Juris
"""
import sys, datetime
import settings
def print_settings_variables(filename = None):
    """
    function prints variable name, their types and values from settings module
    """
    variables = dir(settings)
    printlist = {}
    for v in variables:
        if v[0] != "_":
            s = eval("settings."+v)
            if s.__class__.__name__ != "module":
                if type(s) is not dict:
                    d = []
                    d.append(s.__class__.__name__)
                    d.append(str(s))
                    printlist[v] = d
                else:
                ## each member of dictionary is listed separately
                    for dk, dv in s.items():
                        d = []
                        d.append(dv.__class__.__name__)
                        d.append(str(dv))
                        printlist[v+"["+str(dk)+"]"] = d
          ## substitute absolute path by PROJECTDIR: or DATADIR: where possible
                for dk, dv in printlist.items():
                    if type(dv[1]) is str and dv[0].upper() not in ["PROJECTDIR", "DATADIR"]:
                        dv[1] = dv[1].replace("\\", "/")
                        dv[1] = dv[1].replace(settings.projectDir.replace("\\", "/"), "PROJECTDIR:")
                        dv[1] = dv[1].replace(settings.dataDir.replace("\\", "/"), "DATADIR:")
    if filename != None:
        f = open(filename,"w")            
    else:
        f = sys.stdout    
    f.write("-----Settings dump created on:"+str(datetime.datetime.now()))    
    for dk in sorted(iter(printlist.keys()), key=lambda k: str(k).upper()):
        dv = printlist[dk]
        f.write(dk+"\t"+dv[0]+"\t"+dv[1]+"\n")
    if filename != None:
        f.close()
                                

def merge_settings(filename):
    g = {}
    l = {}
    exec(compile(open(filename, "rb").read(), filename, 'exec'), g, l)
    for k in l:
        if k[0] != "_":
            exec("settings."+k+"=l['"+k+"']")
            
from optparse import OptionParser
parser = OptionParser()
parser.add_option("-m", "--mainpath", dest="mainpath",
                  help="main path of the setup")  ## option to change mainpath of the project
parser.add_option("-c", "--config", dest="config", 
                  help="additional settings.py file to override defaults") ## option for localtion of configuration (settings) file                                                                        
(options, args) = parser.parse_args()
print(options)
            
            
#g={}
#s={}
#execfile("settings.py",g,s)
#class Struct:
#    def __init__(self, **entries):
#        self.__dict__.update(entries)
#settings = Struct(**s)
#d = {"settings":settings}
#globals().update(d)
