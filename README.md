# ATARI ST Public Floppy Database

This repository public floppy images created by the users and easily accessible for the Atari ST / MegaST / STE / MegaSTE / TT / Falcon computers community through the SidecarTridge Multi-device Floppy Database.

This repository is a way to share with the community the floppy images that are created by the users and that are not available in the public database. The images are uploaded to an external repository, while the metadata is stored in this repository.

## List of floppies available

You can find the full list in the folder here: http://ataristdb.sidecartridge.com/db/*.csv

Where the asterisk is the first letter of the name of the floppy. The database is sharded by the first letter of the name of the floppy to allow the database to be easily parsed by the SidecarTridge Multi-device Floppy Database.

All the floppies added through the pull requests will be added to the database and will be available for the community as follows:
- It will be added to the database in its corresponding shard.
- It will be available in the special shard `_.csv` that contains all the new stuff sorted by most recent addenda. The maximum size of this file is 300 rows, so the oldest will be deleted when they reach this pointer.

## How to contribute

Did you make a game, a demo or a music disk for the Atari ST? Send it to us:

- **With a GitHub account:** fill in the [Submit a disk](https://github.com/sidecartridge/atarist-public-floppy-db/issues/new?template=submit-a-disk.yml) form.
- **Without a GitHub account:** send it by email. You can send several disks in one email. [How to do it](https://docs.sidecartridge.com/sidecartridge-multidevice/publicfloppydb/#how-to-contribute).

Send only disks that you made, or that you have the author's permission to publish.

The category is one of these: `HOMEBREW_GAMES`, `AI_GAMES` (games made mostly with AI tools), `GAMES`, `DEMOS`, `INTROS`, `MUSIC` or `GRAPHICS`.

If you know Git, you can also open a pull request yourself, as explained below. It must add only `.ST` files and change nothing else. For several disks, repeat the `Filename`, `Name`, `Description` and `Category` lines for each one.

## How to create a Pull Request (PR) from the GitHub website

First, you need to have a GitHub account. If you don't have one, you can create one for free at the [GitHub website](https://github.com).

1. Fork the repository by clicking on the "Fork" button on the top right corner of the repository page.

2. Go to your forked repository and click on the "Add file" button and select "Upload files".

3. Drag and drop the Floppy image file to the file selection area.

4. In the `Commit changes` section, simply add the name of the Floppy Image. No need for a description or any other information at this point.

5. Select the "Create a new branch for this commit and start a pull request" option.

6. Enter a name for the branch and click on the "Propose changes" button.

7. **IMPORTANT: On the next page, click on `compare across forks` and select the original repository as the base repository `sidecartridge/atarist-public-floppy-db` and the `main` branch at the left side, and the branch you just created as the head repository at the right side.**

8. On the next page, **edit the description in the following fields**:
    - Filename: Enter the exact filename of the Floppy image file you uploaded. Please match the case and extension of the file. Only .ST files are allowed.
    - Name: Enter the name of the Floppy Image in human readable format. It must be short and descriptive.
    - Description: Describe the program in one or two sentences, in one line. For a menu disk, write a sentence for each program.
    - Category: Enter one of the categories above, in uppercase.

9. Click on the "Create pull request" button.

10. Wait for the repository owner to review your pull request. If everything is correct, your Floppy Image will be added to the database.

11. If there are any issues with your pull request, the repository owner will leave a comment on the pull request page. You can then make the necessary changes and resubmit the pull request.

12. Once your pull request is accepted and merged, you can delete the branch you created for the pull request.

## How to create a Pull Request (PR) from the command line

If you are familiar with Git and the command line, you can also create a pull request from your local machine. No need to explain how to do it here, as you probably already know how to do it. Just make sure to follow the same steps as above and include the Floppy image file in the pull request.

## Disclaimer

The Floppy images provided in this database are for educational and archival purposes only. The repository owner does not condone or support piracy in any form. The Floppy images are provided as-is and without any warranty. Use at your own risk.
## License

See the [LICENSE](LICENSE) file for license rights and limitations.

## Resources 

- [Sidecartridge Multi-device website](https://sidecartridge.com)
- [Sidecartridge Multi-device Booster](https://github.com/sidecartridge/rp2-booster-bootloader) - Where the second phase of the Sidecart ROM Emulator firmware evolution unfolds.
- [Sidecart Multidrive Emulator](https://github.com/sidecartridge/md-drives-emulator) - The firmware with the hard disk and floppy emulation functionality.

## License

The project is licensed under the GNU General Public License v3.0. The full license is accessible in the [LICENSE](LICENSE) file.
