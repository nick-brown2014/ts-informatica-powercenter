-- Step 2a: mirrors session s_Pay_Calendar_Set_Pay_Calendar, PARAMETERS_EXIST branch of
-- rtr_Parameter_Non_Parameter (lkp_Existing_Pay_Period condition
-- PP_NUM = in_PARAM_PP_NUM AND PP_END_YEAR = in_PARAM_PP_END_YEAR), then
-- exp_Set_Current_Pay_Period_Param sets CURR_PP_FLAG = 'Y' via upd_Set_Current_PP_Param.
UPDATE PAY_PERIOD
   SET CURR_PP_FLAG = 'Y'
 WHERE PP_NUM = :pp_num
   AND PP_END_YEAR = :pp_end_year
