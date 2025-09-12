# -*- coding: utf-8 -*-
import datetime,csv

DefaultDateFormat="%Y.%m.%d" 


def ConvertDef(converFunction,x,default=None):
	try:
		return converFunction(x)
	except:
		return default
def ConvertFormatDef(converFunction=datetime.datetime.strptime,x=None,aformat="%Y.%m.%d", default=None):
	try:
		return convertFunction(x,aformat)
	except:
		return default

def toDateDef(d,dformat,default=None):
	try:
		return datetime.datetime.strptime(d,dformat)
	except:
		return default

convertVals={	type([]):lambda x: ConvertDef(list,x),
			type({}):lambda x: ConvertDef(dict,x),
			type(1):lambda x: ConvertDef(int,x),
			type(1.1):lambda x: ConvertDef(float,x),
			type(complex(0.0,0.0)):lambda x:ConvertDef(complex,x),
			type(""):lambda x:ConvertDef(str,x),
			type(datetime.datetime(1970,1,1)):lambda x:toDateDef(x,DefaultDateFormat) }
def TryConvertTo(sourceVal, destType=type(""),RaiseConversationException=False):
	if sourceVal!=None:		
		if destType==type(sourceVal):
			return sourceVal				
		cf=convertVals.get(destType)
		if cf!=None:
			try:
				return cf(sourceVal)
			except:
				if RaiseConversationException:
					raise NameError('TryConvertTo: type conversation error')
				else:
					return None
		else:
			return sourceVal
	else:
		return sourceVal
		
def UniqueVals(valueList):
	return list(set(valueList))
	
class TColumn: 			
	def __init__(self,datatype=None,name="",unit=""):
		self.Unit=unit		
		self.Name=name		
		self.DataType=datatype
		self.Data=[]		
	def append(self,value):
		self.Data.append(TryConvertTo(value,self.DataType))	
	def changeDataType(self,NewType,DefaultVal=None):
		if (DefaultVal!=None)and(NewType!=type(DefaultVal)):
			raise NameError('error: changeDataType - NewType!=type(DefaultVal)') 
		self.DataType=NewType;
		cf=convertVals.get(NewType)
		for i in range(len(self.Data)):		
			if (cf!=None)and(self.Data[i]!=None):
				try:				
					self.Data[i]=cf(self.Data[i])
				except:
					self.Data[i]=DefaultVal

class TTable:
	def __init__(self,FileName="",delimeter="\t",readHeader=False, readUnits=False):
		self.Columns=[]
		self.ColIndex={}
		self.RowIndex={}
		import os
		if (FileName!="")and(FileName!=None)and(os.path.exists(FileName)):			
			self.loadFromFile(FileName,delimeter,readHeader,readUnits)
			print("Load table - ok")
	def __str__(self):
		result="\t".join( map(str,self.getColNames) ) + "\n" + "\t".join( map(str,self.getColUnits) ) + "\n"	
		for i in range(self.rowCount()):
			result=result + "\t".join( map(str,self.getRow(i)) ) +"\n"
	@property
	def ColCount(self):
		return self.colCount()
	def colCount(self):
		return len(self.Columns)
	@property
	def RowCount(self):
		return self.rowCount()
	def rowCount(self):
		if len(self.Columns)<1:
			return 0
		else:
			return len(self.Columns[0].Data)
	def createColNameIndex(self):
		self.ColIndex={}
		for i in range(len(self.Columns)):
			self.ColIndex.update({self.Columns[i].Name:i})
	def sortByCol(self,col,reverse=False ):
		self.RowIndex={}		
		idx=sorted(list(range(len(col.Data))),key=lambda x:col.Data[x],reverse=reverse)
		#for c in self.Columns:
		#	c.Data=[ c.Data[i] for i in idx]
		self.reordertByIndex(idx)
	def reordertByIndex(self,OrderIndex=[] ):
		self.RowIndex={}		
		if (OrderIndex!=None)and(len(OrderIndex)==self.rowCount()):
			for c in self.Columns:
				c.Data=[ c.Data[i] for i in OrderIndex]
			
	def addColumn(self,datatype=None,name="",unit="",Sample=None):
		if (Sample!=None)and(type(Sample)==type(TColumn())):
			cl=TColumn(Sample.DataType,Sample.Name,Sample.Unit)
			n1=min(self.rowCount(),len(Sample.Data))			
			cl.Data=[Sample.Data[i] for i in range(n1)]+[None for i in range(n1,self.rowCount())]
		else:			
			cl=TColumn(datatype,name,unit)
			cl.Data=[None for i in range(self.rowCount()) ]	
		self.Columns.append( cl )
		self.ColIndex.update({name:len(self.Columns)-1})
#		self.createColNameIndex()
		return cl
	def getCol(self,NameOrNr):
		#!!!!! if Name call createColNameIndex		
		if type(NameOrNr)==type(1):
			return self.Columns[NameOrNr]
		else:
			cn=self.ColIndex.get(NameOrNr)
			if cn!=None:
				return self.Columns[cn]
			else:
				return None
	def getSubtable(self,rowIndexList):
		res=TTable()
		for col in self.Columns:
			cl=res.addColumn(datatype=col.DataType,name=col.Name,unit=col.Unit)	
			cl.Data=[col.Data[i] for i in rowIndexList]
		return res
	def addRowList(self,*Vals):				
		self.RowIndex={}
		n=min(len(Vals),len(self.Columns))			
		for i in range(n):			
			self.Columns[i].append(Vals[i])
		for i in range(n,len(self.Columns)):
			self.Columns[i].append(None)	
			
	def addRowDict(self,**Vals):
		#!!!!! call createColNameIndex		
		self.RowIndex={}
		l=[True for i in self.Columns]
		for k,v in list(Vals.items()):
			if type(k)==type(1):
				cnr=k
			else:
				cnr=self.ColIndex.get(k)
			if cnr!=None:
				l[cnr]=False
				self.Columns[cnr].append( v )
		for cnr in range(len(l)):
			if l[cnr]:
				self.Columns[cnr].append(None)
	
	def replaceRowList(self,rowNr=0,Vals=[]):				
		self.RowIndex={}
		n=min(len(Vals),len(self.Columns))			
		for i in range(n):			
			self.Columns[i].Data[rowNr]=Vals[i]
	def replaceRowDict(self,rowNr=0, Vals={}):
		#!!!!! call createColNameIndex		
		self.RowIndex={}
		for k,v in list(Vals.items()):
			if type(k)==type(1):
				cnr=k
			else:	
				cnr=self.ColIndex.get(k)
			if cnr!=None:
				self.Columns[cnr].Data[rowNr]=v			
	def getRow(self,RowNr=0):
		return [self.Columns[i].Data[RowNr] for i in range(len(self.Columns))]
	def getColNames(self):
		return [self.Columns[i].Name for i in range(len(self.Columns))]
	def getColUnits(self):
		return [self.Columns[i].Unit for i in range(len(self.Columns))]		

	def loadFromFile(self,fileName, delimeter="\t",readHeader=False, readUnits=False):
		with open(fileName, "r") as in_file:
			self.loadFromFileObj(in_file, delimeter=delimeter,readHeader=readHeader, readUnits=readUnits)
		#in_file=open(fileName, "rb")
		#reader=csv.reader(in_file,delimiter='\t')
		#self.Columns=[]		
		#if readHeader:		
		#	filerow=reader.next()
		#	for s in filerow:
		#		self.Columns.append( TColumn( datatype=type(""),name=s))
		#if readUnits:
		#	filerow=reader.next()
		#	if len(self.Columns)==0:
		#		for i in range(len(filerow)):
		#			self.Columns.append( TColumn( datatype=type(""),name='Column{0}'.format(i+1),unit=filerow[i]))	
		#	else:			
		#		for i in range(min(len(self.Columns),len(filerow))):
		#			self.Columns[i].Unit=filerow[i]
		#filerow=reader.next()
		#if len(self.Columns)==0:
		#	for i in range(len(filerow)):
		#		col= TColumn( datatype=type(""),name='Column{0}'.format(i+1))
		#		self.Columns.append(col)
		#		#print 'Create Column{0}'.format(i)
		#self.createColNameIndex()
		#self.addRowList(*filerow)
		#for filerow in reader:
		#	self.addRowList(*filerow)		
		#in_file.close()
		#return None
	def saveToFile(self,fileName, writeHeader=False, writeUnits=False):
		with open(fileName, "w") as out_file:
			self.saveToFileObj(out_file, writeHeader=writeHeader, writeUnits=writeUnits)
		#dttype=type(datetime.datetime(1970,1,1))		
		#def ConverToStr(lst):
		#	for i in range(len(lst)):
		#		if (lst[i]!=None)and(type(lst[i])==dttype):
		#			lst[i]=lst[i].strftime(DefaultDateFormat)	
		#	return "\t".join(["" if x==None else str(x) for x in lst])+"\n"
		#out_file = open(fileName, "wb")
		#try:
		#	if writeHeader:
		#		out_file.write( ConverToStr(self.getColNames()) )
		#	if writeUnits:
		#		out_file.write( ConverToStr(self.getColUnits()) )
		#	for i in range(self.rowCount()):		
		#		out_file.write( ConverToStr(self.getRow(i)) )
		#finally:
		#	out_file.close()
		#return None
	def loadFromStringBuffer(self,StringBuffer, delimeter="\t",readHeader=False, readUnits=False):
		import io
		s=io.StringIO(StringBuffer)
		try:
			self.loadFromFileObj(s, delimeter=delimeter,readHeader=readHeader, readUnits=readUnits)
		finally:
			s.close()
	def saveToStringBuffer(self, writeHeader=False, writeUnits=False):
		import io
		s=io.StringIO()
		res=""
		try:
			if self.saveToFileObj(s, writeHeader=writeHeader, writeUnits=writeUnits):
				res=s.getvalue()
		finally:			
			s.close()
		return res
	def loadFromFileObj(self,fileLikeObject, delimeter="\t",readHeader=False, readUnits=False):
		reader=csv.reader(fileLikeObject,delimiter='\t')
		self.Columns=[]		
		if readHeader:		
			#filerow=reader.next()
			for filerow in reader:
				for s in filerow:
					self.Columns.append( TColumn( datatype=type(""),name=s))
				break
		if readUnits:
			#filerow=reader.next()
			for filerow in reader:
				if len(self.Columns)==0:
					for i in range(len(filerow)):
						self.Columns.append( TColumn( datatype=type(""),name='Column{0}'.format(i+1),unit=filerow[i]))	
				else:			
					for i in range(min(len(self.Columns),len(filerow))):
						self.Columns[i].Unit=filerow[i]
				break
		#filerow=reader.next()
		for filerow in reader:
			if len(self.Columns)==0:
				for i in range(len(filerow)):
					col= TColumn( datatype=type(""),name='Column{0}'.format(i+1))
					self.Columns.append(col)
					#print 'Create Column{0}'.format(i)
			self.createColNameIndex()
			self.addRowList(*filerow)
			break
		for filerow in reader:
			self.addRowList(*filerow)		
		return None
	def saveToFileObj(self,fileLikeObject, writeHeader=False, writeUnits=False):
		dttype=type(datetime.datetime(1970,1,1))		
		def ConverToStr(lst):
			for i in range(len(lst)):
				if (lst[i]!=None)and(type(lst[i])==dttype):
					lst[i]=lst[i].strftime(DefaultDateFormat)	
			return "\t".join(["" if x==None else str(x) for x in lst])+"\n"
		try:
			if writeHeader:
				fileLikeObject.write( ConverToStr(self.getColNames()) )
			if writeUnits:
				fileLikeObject.write( ConverToStr(self.getColUnits()) )
			for i in range(self.rowCount()):		
				fileLikeObject.write( ConverToStr(self.getRow(i)) )
		except:
			return False
		return True	
def TestTable():		
	table=TTable()	
	table.loadFromFile("r:\\AAA\\Point_Sources\\WQ.dat",delimeter="\t", readHeader=True,readUnits=True)
	print(table.getColNames())
	print(table.getColUnits())
	table.createColNameIndex()
	table.sortByCol(table.getCol(4))
	table.getCol("DATE").changeDataType(type(datetime.datetime))
	table.getCol("ID").changeDataType(type(1))
	table.getCol(4).changeDataType(type(1.1))
	print(table.getCol("DATE").Data)
	print(len(table.Columns))
	print(len(table.Columns[0].Data))
		
#TestTable()	

	

