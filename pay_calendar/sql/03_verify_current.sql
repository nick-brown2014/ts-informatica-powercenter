-- Step 3: mirrors session s_Pay_Calendar_Verify_Pay_Calendar / mapping m_Pay_Calendar_Verify_Pay_Calendar,
-- lookup override of lkp_Current_Pay_Period. The count feeds exp_Check_Current_Flag.
SELECT COUNT(*) AS COUNT_CURRENT
  FROM PAY_PERIOD
 WHERE CURR_PP_FLAG = 'Y'
