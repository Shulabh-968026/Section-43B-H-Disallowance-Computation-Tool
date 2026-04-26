export default function Footer() {
  return (
    <footer
      className="border-t border-gray-200 bg-gray-50 mt-12"
      data-testid="app-footer"
    >
      <div className="max-w-[1600px] mx-auto px-4 md:px-8 py-6 grid md:grid-cols-2 gap-4 text-xs text-gray-600">
        <div>
          <div className="section-label mb-2 text-gray-500">Statutory Disclaimers</div>
          <p className="leading-relaxed">
            <span className="font-medium text-gray-900">1.</span> Outstanding amount
            includes GST; disallowance is calculated on the gross amount for
            conservative compliance.
          </p>
          <p className="leading-relaxed mt-1">
            <span className="font-medium text-gray-900">2.</span> In the absence of a
            tracked credit agreement, a statutory maximum of 45 days is assumed under
            Section 15 of the MSMED Act, 2006 read with §43B(h) of the Income Tax Act.
          </p>
        </div>
        <div className="md:text-right">
          <div className="section-label mb-2 text-gray-500">Methodology</div>
          <p className="leading-relaxed">
            FIFO bills use Voucher Date + 45 days as the effective due date; Outstanding
            Balance Report bills use the Due Date provided in the source file. Subsequent
            FY payments are matched per ledger via fuzzy name matching and applied in
            FIFO order.
          </p>
        </div>
      </div>
      <div className="border-t border-gray-200 py-3 text-center text-[11px] text-gray-500 font-mono">
        AssureAI · MSS Assure module · Prepared for tax-audit file
      </div>
    </footer>
  );
}
