import type { ReactNode } from 'react'
import type { Tab } from './api'

/** What each model is, in the order they run. Kept next to the code so the explanation and the engine change together. */
export type ModelInfo = { id: string; name: string; bank?: string; tab: Tab | 'extract'; match: string[]; goes: string; does: ReactNode; formula?: ReactNode[]; bankFormula?: ReactNode[]; stops: string }

const S = ({ children }: { children: ReactNode }) => <sub>{children}</sub>

export const MODELS: ModelInfo[] = [
  { id: 'reader', name: 'Filing reader', tab: 'extract', match: [], goes: 'An annual report as a PDF',
    does: 'Finds the balance sheet, profit and loss and cash flow by their headings, reads two years of every line, and assigns each line by rules that know which section they are in. Tested against statements transcribed separately, it matched 1,047 of 1,048 figures.',
    stops: 'It cannot read scanned pages, and figures that appear only in the notes are added by hand.' },
  { id: 'reported', name: 'Reported statements', tab: 'filings', match: ['Reported statements'], goes: 'Every line of the statements, with its source page',
    does: 'Each reported line is assigned to one line of a standard layout, so companies compare. The totals of the standard layout must equal the totals the company printed. If any total is off by more than rounding, the model stops.',
    formula: [<>standard line = sum of the reported lines assigned to it</>], stops: 'Missing figures are never estimated. A gap in the filing is a gap here.' },
  { id: 'ratios', name: 'Ratio analysis', tab: 'analysis', match: ['Ratio analysis'], goes: 'The reported statements, then the forecast ones',
    does: 'Margins, returns, working capital and debt ratios for every year on the same definitions. Fixed rules then flag the movements an analyst would ask about, such as an EBITDA margin that moves by 1.5 points in a year.',
    formula: [<>return on capital = EBIT ÷ (equity + debt)</>, <>cash cycle = days to collect + days of stock − days to pay</>], stops: 'Ratios describe the business. They do not value it.' },
  { id: 'drivers', name: 'Revenue build and drivers', bank: 'Growth and margin drivers', tab: 'forecast', match: ['Revenue build and drivers', 'Growth and margin drivers', 'Growth and cost rules', 'Return and dividend rules'], goes: 'Sales by business, and five years of assumptions with a written reason for each',
    does: 'Revenue grows business by business from volume and price, not from one overall rate. Costs, working capital, spending and dividends each have their own yearly driver. For a bank, the drivers are loans, deposits, interest margin, costs and credit losses.',
    formula: [<>growth = (1 + volume) × (1 + price and mix) − 1</>], bankFormula: [<>net interest income = margin × average interest-earning assets</>], stops: 'The build covers sales. Margins are set for the whole company, not for each business.' },
  { id: 'statements', name: 'Three-statement model', bank: 'Bank balance sheet and profit', tab: 'statements', match: ['Three-statement model', 'Bank balance sheet and profit', 'Net worth forecast'], goes: 'The last reported year and the drivers',
    does: 'Builds the income statement, balance sheet and cash flow for five more years, each feeding the next. Closing cash comes out of the cash flow statement instead of being forced to fit, so a balance sheet that balances is a real test.',
    formula: [<>closing cash = opening cash + operating + investing + financing flows</>, <>assets = liabilities + equity, checked in every year</>], bankFormula: [<>borrowings = assets − deposits − other liabilities − equity</>], stops: 'Interest is charged on opening balances, which avoids a circular model but lags a year of heavy borrowing.' },
  { id: 'capital', name: 'Cost of capital', bank: 'Cost of equity', tab: 'valuation', match: ['Cost of capital', 'Cost of equity'], goes: 'Riskless rate, beta, equity risk premium, cost of debt and market weights',
    does: "The yearly return investors should ask for, given the risk. For a bank only the shareholders’ return is used, because deposits and borrowings are its raw material and not its financing.",
    formula: [<>cost of equity = riskless rate + beta × equity risk premium</>, <>WACC = E⁄V × cost of equity + D⁄V × cost of debt × (1 − tax)</>], stops: 'This is the input the values are most sensitive to, and a judgement. Small changes move the answer a lot.' },
  { id: 'dcf', name: 'Three-stage cash flow (DCF)', tab: 'valuation', match: ['Three-stage cash flow (DCF)'], goes: 'Free cash flow from the three statements, and the cost of capital',
    does: 'Values an industrial company on the cash it generates: five forecast years, ten years in which growth and returns fade to normal, then growth for ever. Debt is taken off, cash added, and the result divided by the shares.',
    formula: [<>FCFF = EBIT × (1 − tax) + depreciation − capital spending − rise in working capital</>, <>value today = Σ FCFF<S>t</S> ÷ (1 + WACC)<sup>t</sup></>, <>value after the fade = NOPAT × (1 − g ÷ return on new investment) ÷ (WACC − g)</>], stops: 'Most of the value lies beyond the five forecast years, so long-run assumptions carry it.' },
  { id: 'ri', name: 'Residual income and sum of the parts', bank: 'Residual income and sum of the parts', tab: 'valuation', match: ['Residual income', 'Sum of the parts'], goes: 'Book value, forecast profit, cost of equity, and the market value of subsidiaries',
    does: 'Values a bank on its book value plus the profit it earns above what shareholders ask for. Listed subsidiaries are added at market value less a 20% holding discount, unlisted ones at book value.',
    formula: [<>residual income<S>t</S> = net profit<S>t</S> − cost of equity × book value<S>t−1</S></>, <>fair price to book = (return on equity − g) ÷ (cost of equity − g)</>], stops: 'It rests on one long-run return on equity, so the sensitivity table matters as much as the figure.' },
  { id: 'cases', name: 'Scenarios and sensitivity', tab: 'cases', match: ['Scenarios and sensitivity', 'Sensitivity'], goes: 'The whole model, run again with different assumptions',
    does: 'Bear, base and bull cases re-run every statement, not only the last step. Tables show the value for each pair of growth and cost of capital, and of growth and cost of goods.', stops: 'The case weights are judgements, not probabilities anyone can measure.' },
  { id: 'reverse', name: 'Reverse valuation', tab: 'cases', match: ['Reverse valuation', 'Sensitivity and reverse valuation'], goes: "Today’s price",
    does: 'Runs the model backwards. It searches for the growth, the cost of capital or the return on equity at which our value would equal the price, one at a time, so you can ask whether that is believable.', stops: 'Each answer changes one thing and holds the rest, which is cleaner than the real world.' },
  { id: 'peers', name: 'Comparable companies', tab: 'peers', match: ['Comparable companies', 'Comparable banks'], goes: "Rivals’ latest yearly results and share prices",
    does: 'Puts rivals on the same multiples and applies the middle one to this company. It answers a different question from the cash flow model: what the market pays for similar businesses, right or wrong.',
    formula: [<>value on earnings = rivals’ middle P⁄E × this company’s earnings per share</>], stops: "On last year’s results only. For models built by rule, the rivals are the nearest in size in the NSE’s own industry, which is a broad group." },
  { id: 'checks', name: 'Model checks and rating', tab: 'checks', match: ['Model checks'], goes: 'Every model above',
    does: 'Tests the figures against the filings, the statements against each other and the valuation against common sense. The rating then follows a fixed rule: Buy at 15% or more above the price, Sell at 10% or more below, Hold in between.', stops: 'A check can show that a model is consistent. It cannot show that a forecast is right.' },
]
