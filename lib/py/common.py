# -*- coding: utf-8 -*-
"""
Created on Tue Mar 18 14:55:36 2014

@author: Juris
"""
import os
import datetime, decimal
import itertools

def ConvertDef(converFunction,x,default=None):
	"""
	Example 
	>>>ConvertDef(int,"123",0)
	>>>ConvertDef(float,"12.3",None)
	"""
	try:
		return converFunction(x)
	except:
		return default
def ConverFormatDef(converFunction=datetime.datetime.strptime,x=None,aformat="%Y.%m.%d", default=None):
	"""
	Example
	>ConverFormatDef(datetime.datetime.strptime,"2003.12.21.",aformat="%Y.%m.%d", default=None)
	"""
	try:
		return converFunction(x,aformat)
	except:
		return default
def strtointdef(f,default=None):
	try:
		return int(f)
	except:
		return default
def strtofloatdef(f,default=None):
	try:
		return float(f)
	except:
		return default
def strtodatedef(d,dformat,default=None):
	try:
		return datetime.datetime.strptime(d,dformat)
	except:
		return default
def ranges(i):
	"""
	function returns ranges of sorted integer list i
	see: http://stackoverflow.com/a/4629241
	"""
	for a, b in itertools.groupby(enumerate(i), lambda x_y: x_y[1] - x_y[0]):
		b = list(b)
		yield b[0][1], b[-1][1]

def formatE_decimal(x, prec=2):
	""" Examples:
	>>> formatE_decimal('0.1613965',10)
	'1.6139650000E-01'
	>>> formatE_decimal('0.1613965',5)
	'1.61397E-01'
	>>> formatE_decimal('0.9995',2)
	'1.00E+00'
	"""
	xx=decimal.Decimal(x) if type(x)==type("") else x
	if xx==0:
		return '0.{dec}E{exp:+03d}'.format(dec=prec*"0", exp=0)
	tup = xx.as_tuple()
	xx=xx.quantize( decimal.Decimal((0,[1],len(tup[1])+tup[2]-prec-1)), decimal.ROUND_HALF_UP )
	tup = xx.as_tuple()
	exp = xx.adjusted()
	sign = '-' if tup.sign else ''
	dec = ''.join(str(i) for i in tup[1][1:prec+1])
	if prec>0:
		return '{sign}{int}.{dec}E{exp:+03d}'.format(sign=sign, int=tup[1][0], dec=dec, exp=exp)
	elif prec==0:
		return '{sign}{int}E{exp:+03d}'.format(sign=sign, int=tup[1][0], exp=exp)
	else:
		return None

def CreateFileDirectory(FileName):
	"""
	creates directory of of a file
	:param FileName:
	:return:
	:param FileName: - name of file
	:return: None
	"""
	dirwsp=os.path.split(FileName)[0]
	if not os.path.exists(dirwsp):
		os.makedirs(dirwsp)