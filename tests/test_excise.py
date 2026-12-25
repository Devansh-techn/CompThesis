from tools.universe.xbrl import duty, net_of_duty


def test_sales_are_shown_net_of_excise_duty_as_screener_shows_them():
    c = {"FourExpenses1D": {"DescriptionOfOtherExpenses": "Excise Duty", "OtherExpenses": "110449300000"},
         "FourExpenses2D": {"DescriptionOfOtherExpenses": "Other Expenses", "OtherExpenses": "122211100000"}}
    d = duty(c, "FourD")
    assert d == 11044.93
    P = {"RevenueFromOperations": 89913.33, "OtherExpenses": 23266.04, "Expenses": 60000.0, "ProfitLossForPeriod": 21018.15}
    net_of_duty(P, d)
    assert P["RevenueFromOperations"] == 78868.4 and P["OtherExpenses"] == 12221.11 and P["ProfitLossForPeriod"] == 21018.15


def test_a_duty_bigger_than_most_of_sales_is_not_trusted():
    P = {"RevenueFromOperations": 100.0}
    net_of_duty(P, 70.0)
    assert P == {"RevenueFromOperations": 100.0}
