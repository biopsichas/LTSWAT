# -*- coding: utf-8 -*-


#fill empty records
#dest	700  600  500  300	313	312	311	307	306	305	304	303	302	100	0	source
#NTOT		1.2	None	0.8	1.9	1.7	2.0	2.1	1.9	1.2	2.2	2.2	1.5	1.6	0.97	0.8	BOD7
#NH4	0.4	None	0.8	0.7	0.25	0.4	0.5	0.7	0.6	0.5	0.4	0.6	0.6	0.6	0.4	NTOT
#NO3	0.5	0.8	0.02	0.2	0.4	0.4	0.3	0.2	0.1	0.3	0.3	0.13	0.15	0.1	0.3	NTOT
#PTOT		0.3	None	0.2	0.16	0.2	0.5	0.4	0.4	0.3	0.4	0.4	0.2	0.4	0.14	0.1	BOD7

#x_L=[700,600,500,300,313,312,311,307,306,305,304,303,302,101,100,0,301,200,900,400]
#NTOT_L=[1.2,1.2,0.8,1.9,1.7,2.0,2.1,1.9,1.2,2.2,2.2,1.5,1.6,0.97,0.97,0.8,1.9,1.9,1.2,0.8]
#NH4_L=[0.4,0.1,0.8,0.7,0.25,0.4,0.5,0.7,0.6,0.5,0.4,0.6,0.6,0.6,0.6,0.4,0.7,0.7,0.4,0.8]
#NO3_L=[0.5,0.8,0.02,0.2,0.4,0.4,0.3,0.2,0.1,0.3,0.3,0.13,0.15,0.1,0.1,0.3,0.2,0.2,0.5,0.02]
#PTOT_L=[0.3,0.3,0.2,0.16,0.2,0.5,0.4,0.4,0.3,0.4,0.4,0.2,0.4,0.14,0.14,0.1,0.16,0.15,0.3,0.2]

x_L=[700,600,500,300,313,312,311,307,306,305,304,303,302,101,100,0,301,200,900,400,3130,3131]
NTOT_L=[1.2,1.2,0.8,1.9,1.7,2.0,2.1,1.9,1.2,2.2,2.2,1.5,1.6,0.97,0.97,0.8,1.9,1.9,1.2,0.8,1.7,1.9]
NH4_L=[0.4,0.1,0.8,0.7,0.25,0.4,0.5,0.7,0.6,0.5,0.4,0.6,0.6,0.6,0.6,0.4,0.7,0.7,0.4,0.8,0.25,0.7]
NO3_L=[0.5,0.8,0.02,0.2,0.4,0.4,0.3,0.2,0.1,0.3,0.3,0.13,0.15,0.1,0.1,0.3,0.2,0.2,0.5,0.02,0.4,0.2]
PTOT_L=[0.3,0.3,0.2,0.16,0.2,0.5,0.4,0.4,0.3,0.4,0.4,0.2,0.4,0.14,0.14,0.1,0.16,0.15,0.3,0.2,0.16,0.2]
PO4_L=[0.5 for i in x_L]
# Added artifficial codes, 3130 - tertiary N treatment (but biological P treatment), 3131 - tertiary P treatment (but biological N treatment)
sbs_index=dict(list(zip(x_L,[i for i in range(len(x_L))])))

def FillEmptyVals_row(NamesValsDict,STCName="STC",BOD7Name="BOD7",NTOTName="NTOT",PTOTName="PTOT",NH4Name="NH4",NO3Name="NO3",PO4Name="PO4"):	
	BOD7,NTOT,NH4,NO3,PTOT,PO4,NOrg,POrg,koeffNr=(None,None,None,None,None,None,None,None,None)	
	STC=NamesValsDict.get(STCName)
	STC=0 if STC==None else STC
	koeffNr=sbs_index.get(STC)
	if koeffNr == None:
		print("WARNING STC code:", STC, " not found")
		koeffNr=sbs_index.get(0) ## default value of sewage treatment code
		
	def Fill1():
		global BOD7,NTOT,NH4,NO3,PTOT,PO4
		BOD7=NamesValsDict.get(BOD7Name)			
		NTOT=NamesValsDict.get(NTOTName)		
		if (NTOT==None)and(BOD7!=None):		
			BOD7=float(BOD7)			
			NTOT=BOD7*NTOT_L[koeffNr]
			NamesValsDict.update({NTOTName:NTOT})
		NTOT=float(NTOT) if NTOT!=None else None
			
		NH4=NamesValsDict.get(NH4Name)			
		if (NH4==None)and(NTOT!=None):
			NTOT=float(NTOT)
			NH4=NTOT*NH4_L[koeffNr]
			NamesValsDict.update({NH4Name:NH4})
		NH4=float(NH4) if NH4!=None else None
			
		NO3=NamesValsDict.get(NO3Name)			
		if (NO3==None)and(NTOT!=None):		
			NTOT=float(NTOT)			
			NO3=NTOT*NO3_L[koeffNr]
			NamesValsDict.update({NO3Name:NO3})
	
		PTOT=NamesValsDict.get(PTOTName)		
		if (PTOT==None)and(BOD7!=None):		
			BOD7=float(BOD7)			
			PTOT=BOD7*PTOT_L[koeffNr]
			NamesValsDict.update({PTOTName:PTOT})
			
		PO4=NamesValsDict.get(PO4Name)		
		if (PO4==None)and(PTOT!=None):		
			PTOT=float(PTOT)			
			PO4=PTOT*PO4_L[koeffNr]
			NamesValsDict.update({PO4Name:PO4})	
				
	#inverse koeff
	def FillBOD7():
		global BOD7,NTOT,NH4,NO3,PTOT,PO4
		if (BOD7==None)and((NTOT!=None)or(PTOT!=None)):	
			v1=float(NTOT)/NTOT_L[koeffNr] if (NTOT!=None) else 0		
			v2=float(PTOT)/PTOT_L[koeffNr] if (PTOT!=None) else 0
			v=max(v1,v2)			
			if v>0.0001:
				BOD7=v
				NamesValsDict.update({BOD7Name:BOD7})			
			return True		
		return False
	def FillNTOT():
		global BOD7,NTOT,NH4,NO3,PTOT,PO4
		if (NTOT==None)and((NH4!=None)or(NO3!=None)):
			v1=float(NH4)/NH4_L[koeffNr] if (NH4!=None) else 0
			v2=float(NO3)/NO3_L[koeffNr] if (NO3!=None) else 0
			v=max(v1,v2)
			if v>0.0001:
				NTOT=v
				NamesValsDict.update({ NTOTName:NTOT})
				return True
		return False		

	Fill1()
	if FillBOD7():
		Fill1()
	if FillNTOT():
		FillBOD7()
		Fill1()

def calculate_organic_nutrients(NamesValsDict, NTOTName="NTOT", PTOTName="PTOT", NH4Name="NH4", NO2Name="NO2", NO3Name="NO3", PO4Name="PO4", NORGName="NORG", PORGName="PORG"):
	NTOT = NamesValsDict.get(NTOTName)	
	if (NTOT != None):
		NORG = float(NTOT)
		NH4 = NamesValsDict.get(NH4Name)			
		if NH4 != None:
			NORG -= float(NH4)
		NO2 = NamesValsDict.get(NO2Name)			
		if NO2 != None:
			NORG -= float(NO2)
		NO3 = NamesValsDict.get(NO3Name)			
		if NO3 != None:
			NORG -= float(NO3)
		NORG = max(NORG, 0.0)	
		NamesValsDict.update({NORGName:NORG})
	PTOT = NamesValsDict.get(PTOTName)	
	if (PTOT != None):
		PORG = float(PTOT)
		PO4 = NamesValsDict.get(PO4Name)			
		if PO4 != None:
			PORG -= float(PO4)
		PORG = max(PORG, 0.0)	
		NamesValsDict.update({PORGName:PORG})
