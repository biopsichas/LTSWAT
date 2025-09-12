# -*- coding: utf-8 -*-
"""
Created on Tue May 20 12:22:42 2014

@author: Juris
"""
import csv
class TtxtField:
	def __init__(self,aname):
		self.name=aname
class Ttxtrow:
	def __init__(self):
		self.row={}
	def getValue(self,fieldname):
		if fieldname.upper() in self.row:
			return self.row[fieldname.upper()]
		else:
			return None
	def setValue(self,fieldname,value):
		self.row[fieldname]=value
	def values(self):
		return self.row
	def clear(self):
		self.row={}
class TtxtCursor:
	def __init__(self):
		self.filename=""
		self.in_file=None
		self.reader = None
		self.fields={}
		self.row=None
	def SearchCursor(self,filename,delimiter='\t'):
		self.in_file = open(filename, "rb")
		self.reader=csv.reader(self.in_file,delimiter=delimiter)
		header=next(self.reader)	
		self.fields=dict((header[i].upper(),i) for i in range(0,len(header)))
		self.filename=filename
		self.row=Ttxtrow()
		return self
	def ListFields(self):		
		return [TtxtField(w) for w in sorted(self.fields, key=self.fields.get)]
	def close(self):
		if self.in_file!=None:
			self.in_file.close()
			del self.reader
			del self.row
#			print "Closed:",self.filename
			self.__init__()
	def __del__(self):
		self.close()
		return
	def __iter__(self):
		return self
	def __next__(self): 
		if self.reader!=None:
			res=next(self.reader)
			if res==None:
				raise StopIteration
			else:
				self.row.clear()
				for f,n in self.fields.items():
					self.row.setValue(f,res[n])
				return self.row
		else:
			raise StopIteration
def SearchCursor(filename,delimiter='\t'):
	return TtxtCursor().SearchCursor(filename,delimiter)
def ListFields(filename,delimiter='\t'):
	ct=SearchCursor(filename,delimiter)
	f=ct.ListFields()
	ct.close()
	return f
#tr=txtReader.searchCursor("u:\\Grupas\\AAA\\Lietuva2014\\Setup\\GIS\\hrufert.txt")
#for row in tr:
#	print row.values()
#tr.close()	
