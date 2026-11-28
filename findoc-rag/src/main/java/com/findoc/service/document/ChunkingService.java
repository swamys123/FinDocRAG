package com.findoc.service.document;

import org.springframework.stereotype.Service;

import java.util.*;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

@Service
public class ChunkingService {
    public static final int CHUNK_SIZE_TOKENS = 512;
    public static final int OVERLAP_TOKENS = 50;
    private static final Pattern TOKEN = Pattern.compile("\\S+");
    private static final Pattern NUMBERED_HEADING = Pattern.compile(
        "(?i)^(?:section\\s+)?\\d+(?:\\.\\d+)*(?:\\s*[-:–.]\\s*|\\s+)[A-Z][^.!?]{2,100}$");

    public List<String> chunk(String text) {
        return chunkWithMetadata(text).stream().map(Chunk::content).toList();
    }

    public List<Chunk> chunkWithMetadata(String text) {
        if (text == null || text.isBlank()) return List.of();
        return split(text, null);
    }

    public List<Chunk> chunkPages(List<DocumentTextExtractor.PageText> pages) {
        List<Chunk> chunks = new ArrayList<>();
        for (DocumentTextExtractor.PageText page : pages) {
            if (page.text() != null && !page.text().isBlank()) {
                chunks.addAll(split(page.text(), page.pageNumber()));
            }
        }
        return chunks;
    }

    private List<Chunk> split(String text, Integer pageNumber) {
        List<Integer> starts = new ArrayList<>();
        List<Integer> ends = new ArrayList<>();
        Matcher tokenMatcher = TOKEN.matcher(text);
        while (tokenMatcher.find()) {
            starts.add(tokenMatcher.start());
            ends.add(tokenMatcher.end());
        }

        List<Chunk> chunks = new ArrayList<>();
        int step = CHUNK_SIZE_TOKENS - OVERLAP_TOKENS;
        for (int startToken = 0; startToken < starts.size(); startToken += step) {
            int endToken = Math.min(startToken + CHUNK_SIZE_TOKENS, starts.size());
            String content = text.substring(starts.get(startToken), ends.get(endToken - 1)).trim();
            chunks.add(new Chunk(content, pageNumber, sectionHeading(text, starts.get(startToken), ends.get(endToken - 1))));
            if (endToken == starts.size()) break;
        }
        return chunks;
    }

    private String sectionHeading(String text, int chunkStart, int chunkEnd) {
        String preceding = null;
        String firstWithinChunk = null;
        Matcher lines = Pattern.compile("(?m)^([^\\r\\n]+)$").matcher(text);
        while (lines.find()) {
            String line = lines.group(1).trim();
            if (!isSectionHeading(line)) {
                continue;
            }
            if (lines.start() < chunkStart) {
                preceding = line;
            } else if (lines.start() <= chunkEnd) {
                firstWithinChunk = line;
                break;
            }
        }
        return firstWithinChunk == null ? preceding : firstWithinChunk;
    }

    private boolean isSectionHeading(String line) {
        if (line.length() > 120 || line.length() < 4) {
            return false;
        }
        if (NUMBERED_HEADING.matcher(line).matches()) {
            return true;
        }
        long letterCount = line.chars().filter(Character::isLetter).count();
        return !line.contains("|") && letterCount >= 3 && line.equals(line.toUpperCase(Locale.ROOT));
    }

    public record Chunk(String content, Integer pageNumber, String sectionHeading) {}
}
