filecio_template=""".cio file 2014.10.17 19:07:12 PAICSWAT




General Information/Watershed Configuration
      fig.fig
 {NBYR}                  | NBYR: Number of years simulated
 {IYR}                | IYR: Beginning year of simulation
 {IDAF}                    | IDAF: Beginning julian day of simulation
 {IDAL}                 | IDAL: Ending julian day of simulation
Climate:
 0                   | IGEN: Random number seed cycle code
 1                   | PCPSIM: precipitation simulation code: 1=measured, 2=simulated
 0                   | IDT: Rainfall data time step
 0                   | IDIST: rainfall distribution code: 0 skewed, 1 exponential
 1.3                 | REXP: Exponent for IDIST=1
 1                   | NRGAGE: number of pcp files used in simulation
 1                   | NRTOT: number of precip gage records used in simulation
 1                   | NRGFIL: number of gage records in each pcp file
 1                   | TMPSIM: temperature simulation code: 1=measured, 2=simulated
 1                   | NTGAGE: number of tmp files used in simulation
 1                   | NTTOT: number of temp gage records used in simulation
 1                   | NTGFIL: number of gage records in each tmp file
 1                   | SLRSIM: Solar radiation simulation Code: 1=measured, 2=simulated
 1                   | NSTOT: number of solar radiation records in slr file
 1                   | RHSIM: relative humidity simulation code: 1=measured, 2=simulated
 1                   | NHTOT: number of relative humidity records in hmd file
 1                   | WNDSIM: Windspeed simulation code: 1=measured, 2=simulated
 1                   | NWTOT: number of wind speed records in wnd file
 0                   | FCSTYR: beginning year of forecast period
 0                   | FCSTDAY: beginning julian date of forecast period
 0                   | FCSTCYCLES: number of time to simulate forecast period
Precipitation Files:
     pcp1.pcp                                                                  
                                                                               
                                                                               
Temperature Files:
     tmp1.tmp                                                                  
                                                                               
                                                                               
      slr.slr
      hmd.hmd
      wnd.wnd
      cst.cst
Watershed Modeling Options:
   basins.bsn
Database Files:
     crop.dat
     till.dat
     pest.dat
     fert.dat
    urban.dat
Special Projects:
 0                   | ISPROJ: special project: 1=repeat simulation
 0                   | ICLB: auto-calibration option: 0=no, 1=yes
             
Output Information:
 1                   | IPRINT: print code (month, day, year)
 {NYSKIP}                   | NYSKIP: number of years to skip output printing/summarization
 0                   | ILOG: streamflow print code: 1=print log of streamflow
 0                   | IPRP: print code for output.pst file: 1= print pesticide output
 0                   | IPRS: print code for final soil chemical data (.chm format)
Reach output variables:
 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0
Subbasin output variables:
 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0
HRU output variables:
 1 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0
HRU data to be printed:
 1 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0
ATMOSPERIC DEPOSITION
     ATMO.ATM
 0                   | IPHR: print code for hourly output 0=no 1=yes (hourq.out)
 0                   | ISTO: print code for soil storage 0=no 1=yes (soilst.out)
 0                   | ISOL: code for printing output.sol file (formerly output.sol - now output.snu) (0/1)
 0                   | I_SUBW:headwater code (0=do not route; 1=route)

 0                   | IA_B:print ascii or binary files 0 - ascii, 1 - binary
 0                   | IHUMUS:turn on output.wqr output file ihumus = 0 (do not print file) ihumus = 1 (print formerly watqual.out - now output.wql)
 0                   | ITEMP:flag for output files named tempvel.out and tempdep.out
 0                   | ISNOW:output by elevation band to (formerly snowband.out)
 0                   | IMGT:Code for output.mgt file
 0                   | IWTR:Code for output.wtr and output.pot files
 0                   | ICALEN:code for writing out calendar day or julian day to output.rch, .sub, .hru files
"""
