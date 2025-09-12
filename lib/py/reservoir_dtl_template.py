#reservoir_dtl_template="""name                   conds      alts      acts     !reservoir
#{name}              2         2         2
#var                      obj   obj_num           lim_var            lim_op     lim_const      alt1      alt2
#vol                      res         0              pvol                 *             1         >         -
#vol                      res         0              pvol                 *             1         -         <
#act_typ                  obj   obj_num              name            option         const        const2                fp  outcome
#release                  res         0         over_prin              days      {releasedays:.1f}         0              pvol  y  n
#release                  res         0         min_outfl        inflo_rate      {minflow:.3f}             0              null  n  y"""
#reservoir_dtl_template="""name                     conds      alts      acts
#{name}                1         1         1
#var                        obj   obj_num           lim_var            lim_op     lim_const      alt1
#vol                        res         0              pvol                 *       1.00000         >
#act_typ                    obj   obj_num              name            option         const        const2                fp  outcome
#release                    res         0         over_prin              days       {releasedays:.1f}   {minflow:.3f}    pvol  y"""
reservoir_dtl_template="""name                     conds      alts      acts  
{name}                2         2         2  
var                        obj   obj_num           lim_var            lim_op     lim_const      alt1      alt2
vol                        res         0              pvol                 *       1.00000         >        - 
vol                        res         0              pvol                 *       1.00000         -        <  
act_typ                    obj   obj_num              name            option         const        const2                fp  outcome           
release                    res         0         over_prin              days       {releasedays:.1f}   {minflow:.3f}        pvol  y n
release                    res         0        below_prin              rate       {minflow:.3f}       0.0                  null  n y"""
