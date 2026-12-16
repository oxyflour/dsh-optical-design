from search import ids, read, search, settings


if __name__ == '__main__':
    lens = read(ids[2])
    # Leave clearance for a -5 um gap perturbation after S12.
    lens['surfaces'][11]['thickness_mm'] += .002
    lens['surfaces'][13]['thickness_mm'] -= .002
    settings['pupil_grid'] = 64
    search(lens, 'fine-B', 2.)
