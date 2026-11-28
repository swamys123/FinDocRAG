package com.findoc.service.document;

import org.apache.pdfbox.pdmodel.PDDocument;
import org.apache.pdfbox.pdmodel.PDPage;
import org.apache.pdfbox.pdmodel.PDPageContentStream;
import org.apache.pdfbox.pdmodel.font.PDType1Font;
import org.apache.pdfbox.pdmodel.font.Standard14Fonts;
import org.junit.jupiter.api.Test;

import java.io.ByteArrayOutputStream;

import static org.assertj.core.api.Assertions.assertThat;

class DocumentTextExtractorTest {
    @Test
    void extractsPdfTextByPage() throws Exception {
        byte[] pdfBytes;
        try (PDDocument pdf = new PDDocument(); ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            addPage(pdf, "Section 1 - Overview");
            addPage(pdf, "Section 2 - Fees");
            pdf.save(output);
            pdfBytes = output.toByteArray();
        }

        DocumentTextExtractor.Extraction extraction =
            new DocumentTextExtractor().extract("application/pdf", pdfBytes);

        assertThat(extraction.pageCount()).isEqualTo(2);
        assertThat(extraction.pages()).extracting(DocumentTextExtractor.PageText::pageNumber).containsExactly(1, 2);
        assertThat(extraction.pages()).extracting(DocumentTextExtractor.PageText::text)
            .anySatisfy(text -> assertThat(text).contains("Section 1 - Overview"))
            .anySatisfy(text -> assertThat(text).contains("Section 2 - Fees"));
    }

    private void addPage(PDDocument pdf, String text) throws Exception {
        PDPage page = new PDPage();
        pdf.addPage(page);
        try (PDPageContentStream content = new PDPageContentStream(pdf, page)) {
            content.beginText();
            content.setFont(new PDType1Font(Standard14Fonts.FontName.HELVETICA), 12);
            content.newLineAtOffset(50, 700);
            content.showText(text);
            content.endText();
        }
    }
}
