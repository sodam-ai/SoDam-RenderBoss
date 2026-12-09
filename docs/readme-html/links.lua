-- Pandoc filter used to build README.html and README.en.html from the Markdown files.
--
-- 1) The Markdown files link to each other as README.md / README.en.md; in the HTML pages those
--    links must open the sibling HTML page instead, so the documents work when opened from a
--    local folder.
-- 2) Every table cell gets a data-label attribute holding its column heading. The page CSS uses it
--    to show each row as a stacked "label: value" block on narrow (phone) screens, so wide tables
--    stay readable without sideways scrolling. No JavaScript is involved.

function Link(el)
  if el.target == "README.md" then
    el.target = "README.html"
  elseif el.target == "README.en.md" then
    el.target = "README.en.html"
  end
  return el
end

function Table(tbl)
  local labels = {}
  if tbl.head and #tbl.head.rows > 0 then
    for i, cell in ipairs(tbl.head.rows[1].cells) do
      labels[i] = pandoc.utils.stringify(cell.contents)
    end
  end
  for _, body in ipairs(tbl.bodies) do
    for _, row in ipairs(body.body) do
      for i, cell in ipairs(row.cells) do
        if labels[i] and labels[i] ~= "" then
          cell.attr.attributes["data-label"] = labels[i]
        end
      end
    end
  end
  return tbl
end
