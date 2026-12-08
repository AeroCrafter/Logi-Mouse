/* nRF52833 DK with Nordic S140 v7.2.0. Reserve application-independent
 * flash below 0x27000 for the SoftDevice and its master boot record. */
MEMORY
{
    FLASH : ORIGIN = 0x27000, LENGTH = 0x59000
    RAM : ORIGIN = 0x20008000, LENGTH = 0x18000
}
