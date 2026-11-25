import logging
from typing import Dict, AsyncIterator

logger = logging.getLogger("pii_stream")

class StreamingDeanonymizer:
    """
    Real-time streaming token transformer that reconstructs PII placeholders
    (like <PERSON_1>, <EMAIL_ADDRESS_1>) that may be split across multiple SSE chunks,
    replaces them with their original values on the fly, and yields smooth tokens.
    """
    def __init__(self, vault_map: Dict[str, str], max_placeholder_len: int = 50):
        self.vault_map = vault_map or {}
        self.max_placeholder_len = max_placeholder_len
        self.buffer = ""

    def process_chunk(self, chunk: str) -> str:
        """
        Processes an incoming string chunk and returns any deanonymized text ready to yield.
        """
        if not self.vault_map:
            return chunk

        self.buffer += chunk
        emitted_parts = []

        while self.buffer:
            open_bracket_pos = self.buffer.find("<")

            if open_bracket_pos == -1:
                # No open bracket in buffer: the entire buffer is safe to emit
                emitted_parts.append(self.buffer)
                self.buffer = ""
                break
            elif open_bracket_pos > 0:
                # Text exists before the '<': emit that plain text immediately
                emitted_parts.append(self.buffer[:open_bracket_pos])
                self.buffer = self.buffer[open_bracket_pos:]
                # Buffer now starts with '<'
                continue

            # Here, buffer starts with '<'
            close_bracket_pos = self.buffer.find(">")
            if close_bracket_pos != -1:
                # Complete placeholder tag detected!
                tag = self.buffer[:close_bracket_pos + 1]
                # Replace with original value from vault if present, otherwise preserve tag
                replacement = self.vault_map.get(tag, tag)
                emitted_parts.append(replacement)
                self.buffer = self.buffer[close_bracket_pos + 1:]
            else:
                # We have '<' without a closing '>'. Check if it exceeds max placeholder length.
                if len(self.buffer) > self.max_placeholder_len:
                    # Not a valid placeholder tag, release the leading '<' and keep checking
                    emitted_parts.append(self.buffer[0])
                    self.buffer = self.buffer[1:]
                else:
                    # Still waiting for closing '>' in subsequent chunks
                    break

        return "".join(emitted_parts)

    def flush(self) -> str:
        """
        Flushes any remaining buffer at the end of the stream.
        """
        remaining = self.buffer
        self.buffer = ""
        return remaining

async def deanonymize_stream(
    token_stream: AsyncIterator[str], 
    vault_map: Dict[str, str]
) -> AsyncIterator[str]:
    """
    Async generator wrapper that pipes tokens through StreamingDeanonymizer.
    """
    deanonymizer = StreamingDeanonymizer(vault_map)
    try:
        async for chunk in token_stream:
            out = deanonymizer.process_chunk(chunk)
            if out:
                yield out
    finally:
        remaining = deanonymizer.flush()
        if remaining:
            yield remaining

