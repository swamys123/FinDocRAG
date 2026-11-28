package com.findoc.service.document;

import org.apache.pdfbox.Loader;
import org.apache.pdfbox.text.PDFTextStripper;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

@Component
public class DocumentTextExtractor {
    public Extraction extract(String fileType, byte[] content) throws IOException {
        if ("text/plain".equals(fileType)) {
            return new Extraction(new String(content, StandardCharsets.UTF_8), null);
        }
        try (var pdf = Loader.loadPDF(content)) {
            PDFTextStripper stripper = new PDFTextStripper();
            List<PageText> pages = new ArrayList<>(pdf.getNumberOfPages());
            for (int pageNumber = 1; pageNumber <= pdf.getNumberOfPages(); pageNumber++) {
                stripper.setStartPage(pageNumber);
                stripper.setEndPage(pageNumber);
                pages.add(new PageText(pageNumber, stripper.getText(pdf)));
            }
            String text = pages.stream().map(PageText::text).collect(Collectors.joining("\n"));
            return new Extraction(text, pdf.getNumberOfPages(), pages);
        }
    }

    public record Extraction(String text, Integer pageCount, List<PageText> pages) {
        public Extraction(String text, Integer pageCount) {
            this(text, pageCount, List.of());
        }

        public Extraction {
            pages = List.copyOf(pages);
        }
    }

    public record PageText(int pageNumber, String text) {}
}