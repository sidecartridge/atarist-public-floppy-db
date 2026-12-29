# New Floppy Image Submission

Thank you for your contribution! Please fill out the following fields to help us process your Floppy Image submission.

---

Filename: your-file-name-image.st (Please read the guidelines below)

Name: The Floppy Image Title

Description: A short description of the Floppy Image and what it is about.

Category: A single word describing the category. Recommended values are `DEMOS`, `GRAPHICS`, `MUSIC`,  `GAMES`, `INTROS`, `HOMEBREW_GAMES` and `AI_GAMES` (games created mostly with AI tools; use `HOMEBREW_GAMES` for other new homebrew games). But another descriptive type can be used. Uppercase, please.

---

## Submission Guidelines

- **Include the Floppy Image File**:
  - A pull request can add several floppy images. Repeat the **Filename**, **Name**, **Description** and **Category** lines for each one, in the same order, and change nothing else.
  - Only .ST files are accepted.
  - Please include the **binary file** with the floppy image in the **root folder** of the repository in your pull request.
  - The filename must **match exactly** (case-sensitive) the name specified in the **Filename** field above.
  - The file name must not contain the following characters: `!@#$%^&*()+=[]{}|;:'",<>/?` and spaces. Use `-` or `_` instead.
  - The file name must not be in use by another image, ignoring upper and lower case. Send a new version of a published image with a new name, such as `MYGAME-V2.st`.

- **Fill Out the Fields**:
  - Please fill out all the fields above. The texts are there as placeholders.
  - The **Name** should be the title of the game, must be unique, and should not contain any special characters. It will be used as the name to sort and index in the database. Put the important part first: newer apps show only the first 40 characters.
  - The **Filename** should be the name of the Floppy image file. Please match the case exactly.
  - The **Description** is required, in one line: one or two sentences on what the program is, who made it and what is special about it. For a menu disk, write a sentence for each program. The computer, the memory it needs and the controls are welcome.
  - The **Category** should be an uppercase single word describing the category of the floppy image. Recommended values are `DEMOS`, `GRAPHICS`, `MUSIC`,  `GAMES`, `INTROS`, `HOMEBREW_GAMES` and `AI_GAMES` (games created mostly with AI tools; use `HOMEBREW_GAMES` for other new homebrew games). But another descriptive type can be used.

- **Processing and Upload**:
  - Upon approval, your Floppy image will be **uploaded to the public database**.
  - The index files (`images_crc32.csv`, `images.log`) will be updated accordingly in the repository.
  - **Note**: The Floppy image file will be **deleted from the repository** after processing.

---

**Important**: By submitting this pull request, you confirm that you have the rights to distribute this Floppy Image and that it complies with all applicable laws and regulations. Your Floppy image will not be stored in the Github repository after processing.