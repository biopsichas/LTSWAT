# -*- coding: utf-8 -*-
import os, threading, settings
from CalcThreads import HardDrive_rlock, Output_rlock
#
#Thread safe writing 
#
def GetLogFilePath():
    if hasattr(settings,"LogFileName"):
        logfilepath=settings.setupsDir+"/"+settings.LogFileName
        return logfilepath
    else: 
        return None
def ClearLogFile():
    with HardDrive_rlock:
        logfilepath=GetLogFilePath()
        if logfilepath!=None:
            if os.path.exists(logfilepath):
                os.remove(logfilepath) 

def WriteToLogFile(OutText):
    with HardDrive_rlock:
        logfilepath=GetLogFilePath()
        if logfilepath!=None:        
            with open(logfilepath, "a+") as OptLogFile:
                OptLogFile.write(OutText)

def WriteScreen(OutText):
    with Output_rlock:
        print(OutText)