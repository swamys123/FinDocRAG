package com.findoc.service.document;

import org.junit.jupiter.api.Test;
import static org.assertj.core.api.Assertions.assertThat;

class ChunkingServiceTest {
    @Test
    void createsOverlappingChunksWithConfiguredBounds() {
        String text = String.join(" ", java.util.Collections.nCopies(600, "word"));
        var chunks = new ChunkingService().chunk(text);
        assertThat(chunks).hasSize(2);
        assertThat(chunks.get(0).split(" ")).hasSize(512);
        assertThat(chunks.get(1).split(" ")).hasSize(138);
    }

    @Test
    void pageChunkingRetainsPageHeadingAndTableLayout() {
        String pageOne = "Section 1 - Overview\n" + String.join(" ",
            java.util.Collections.nCopies(520, "word")) + "\n| Fee | Rate |\n| SGD 10 | 5% |";
        var chunks = new ChunkingService().chunkPages(java.util.List.of(
            new DocumentTextExtractor.PageText(2, pageOne),
            new DocumentTextExtractor.PageText(3, "Section 2 - Fees\nRetainer terms apply.")));

        assertThat(chunks).hasSize(3);
        assertThat(chunks.get(0).pageNumber()).isEqualTo(2);
        assertThat(chunks.get(0).sectionHeading()).isEqualTo("Section 1 - Overview");
        assertThat(chunks.get(1).pageNumber()).isEqualTo(2);
        assertThat(chunks.get(1).sectionHeading()).isEqualTo("Section 1 - Overview");
        assertThat(chunks.get(2).pageNumber()).isEqualTo(3);
        assertThat(chunks.get(2).sectionHeading()).isEqualTo("Section 2 - Fees");
        assertThat(String.join("\n", chunks.stream().map(ChunkingService.Chunk::content).toList()))
            .contains("| Fee | Rate |")
            .contains("| SGD 10 | 5% |");
    }

    @Test
    void longDocumentsProduceMoreChunksThanTheDefaultRetrievalLimit() {
        String text = String.join(" ", java.util.Collections.nCopies(5_000, "filler"));

        assertThat(new ChunkingService().chunk(text)).hasSize(11);
    }
}
