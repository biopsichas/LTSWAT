# -*- coding: utf-8 -*-
"""
Created on Thu Mar 20 09:47:39 2014
configuration parameters for scripts
@author: Juris
"""
import sys,os
from typing import NamedTuple
#read pyPAICSWAT directory
pyPAICSWAT_Dir=os.path.abspath(os.path.dirname(__file__))
print("PyPAICSWATDir:",pyPAICSWAT_Dir)
binPath=pyPAICSWAT_Dir+"\\..\\bin\\"

SWAT_EXE_Version = NamedTuple("SWAT_EXE_Version", [('SWAT1', int), ('SWAT2', int),('SWAT3', int),('PAIC', int),('release',str),('debug',str),('description',str)])

def GetSWAT_EXE_Path(version:SWAT_EXE_Version):
    releasev = os.path.abspath(pyPAICSWAT_Dir+f'\\..\\swatplus.editor\\swat_exe\\{version.release}')
    debugv = os.path.abspath(  pyPAICSWAT_Dir+f'\\..\\swatplus.editor\\swat_exe\\{version.debug}')
    return releasev, debugv
#########################################################################################
#########################################################################################
#########################################################################################
# SWAT+ executable

#SWAT_EXE_v0 = SWAT_EXE_Version(60,5,2,0,"","","rev60.5.2_64rel")
SWAT_EXE_v1 = SWAT_EXE_Version(60,5,3,1,"rev60.5.2_64rel_PAIC.exe","rev60.5.2_64debug_PAIC.exe","rev60.5.4_alpha_Jeff_PAIC")
SWAT_EXE_v2 = SWAT_EXE_Version(60,5,4,2,"SWAT_PLUS_Commits_on_2022.01.10.exe","","rev60.5.4_alpha_Albert_PAIC 0")
SWAT_EXE_v3 = SWAT_EXE_Version(60,5,4,3,"SWAT_PLUS_Commits_on_2022.01.12.exe","","rev60.5.4_alpha_Albert_PAIC 1")
SWAT_EXE_v4 = SWAT_EXE_Version(60,5,4,4,"SWAT_PLUS_GIT_2022.03.24.exe","SWAT_PLUS_GIT_2022.03.24_DEBUD.exe",
                                                       "rev60.5.4_alpha_Nancy_PAIC")
SWAT_EXE_v5 = SWAT_EXE_Version(60,5,4,5,"SWAT_PLUS_GIT_2022.04.28.exe","","rev60.5.4_official&PAIC")
SWAT_EXE_v6 = SWAT_EXE_Version(60,5,4,6,"SWAT_PLUS_GIT_2022.05.20.exe","","PAIC N")
SWAT_EXE_v7 = SWAT_EXE_Version(60,5,4,7,"SWAT_PLUS_GIT_2022.05.20.exe","","SWAT_PLUS Editor 2.1.2")
SWAT_EXE_v8 = SWAT_EXE_Version(60,5,4,8,"SWAT_PLUS_GIT_2022.06.02.exe","","PAIC P")
SWAT_EXE_v9 = SWAT_EXE_Version(60,5,4,9,"SWAT_PLUS_GIT_2022.06.07.exe","","PAIC forest")

SelectedSWATVersion = SWAT_EXE_v9
SWAT_EXE, SWAT_EXE_debug = GetSWAT_EXE_Path(SelectedSWATVersion)

## PAICSWAT_EXE file
PAICSWAT_EXE = binPath+"paicswat.exe"

def SetSelectedSWATVersion(newVersion:SWAT_EXE_Version):
  global SelectedSWATVersion,SWAT_EXE,SWAT_EXE_debug
  SelectedSWATVersion=newVersion
  SWAT_EXE, SWAT_EXE_debug = GetSWAT_EXE_Path(newVersion)

def compareVesrsion(va,vb):
    if va[0]<vb[0]:
        return -1
    elif va[0]>vb[0]:
        return 1
    else:
        if va[1]<vb[1]:
            return -1
        elif va[1]>vb[1]:
            return 1
        else:
            if va[2]<vb[2]:
                return -1
            elif va[2]>vb[2]:
                return 1
            else:
                if va[3]<vb[3]:
                    return -1
                elif va[3]>vb[3]:
                    return 1
                else:
                    return 0



