-- Step 1: mirrors session s_Pay_Calendar_Reset_Pay_Calendar / mapping m_Pay_Calendar_Reset_Pay_Calendar
-- Source filter PAY_PERIOD.CURR_PP_FLAG = 'Y', exp_Initial sets o_CURR_PP_FLAG = NULL,
-- upd_Reset_Current_PP flags the row DD_UPDATE against target PAY_PERIOD.
UPDATE PAY_PERIOD
   SET CURR_PP_FLAG = NULL
 WHERE CURR_PP_FLAG = 'Y'
