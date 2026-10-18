function RawBlock(element)
  if element.format ~= "tex" or not element.text:match("\\newpage") then
    return nil
  end

  if FORMAT:match("docx") then
    return pandoc.RawBlock(
      "openxml",
      '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'
    )
  end

  if FORMAT:match("html") then
    return pandoc.RawBlock(
      "html",
      '<div style="break-before: page; page-break-before: always;"></div>'
    )
  end

  return element
end
