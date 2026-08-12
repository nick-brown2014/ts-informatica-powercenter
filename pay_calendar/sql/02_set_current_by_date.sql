-- Step 2b: mirrors session s_Pay_Calendar_Set_Pay_Calendar, PARAMETERS_NOT_EXIST branch.
-- exp_Set_Date sets o_CURRENT_DATE = TRUNC(SESSSTARTTIME); lkp_New_Current_Pay_Period condition is
-- PP_START_DTE <= in_CURRENT_DATE AND PP_END_DTE >= in_CURRENT_DATE; then
-- exp_Set_Current_Pay_Period_Non_Param sets CURR_PP_FLAG = 'Y' via upd_Set_Current_PP_Non_Param.
UPDATE PAY_PERIOD
   SET CURR_PP_FLAG = 'Y'
 WHERE TRUNC(:run_date) BETWEEN PP_START_DTE AND PP_END_DTE
