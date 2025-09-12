# -*- coding: utf-8 -*-
class SettingsHlpr:
     def SettingsToDict(self):
         return self.__dict__
     def UpdateSettings(self,**SettingsDict):
         for k in list(self.__dict__.keys()):
             v=SettingsDict.get(k)
             if v!=None:
                 self.__dict__[k]=v