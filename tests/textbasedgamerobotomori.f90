!======================================================================
! ROBOTO MORI - a text-based sci-fi quest
!
! Objetivo: coletar tres itens (Power Cell, Keycard, Atomizer Ray)
! e, com tudo em maos, ir ate a localizacao final para usar o
! Atomizer Ray em Replicator Sam.
!======================================================================
program roboto_mori
  implicit none

  ! Localizacoes
  integer, parameter :: LOC_STREET   = 1
  integer, parameter :: LOC_CYBER    = 2
  integer, parameter :: LOC_GARAGE   = 3
  integer, parameter :: LOC_DOWNTOWN = 4
  integer, parameter :: LOC_CHAMBER  = 5

  integer :: loc, opt, moves
  logical :: running, won, acted
  logical :: has_cell, has_keycard, has_ray
  logical :: seen_cyber, seen_garage, seen_downtown

  ! Estado inicial
  loc           = LOC_STREET
  moves         = 0
  running       = .true.
  won           = .false.
  has_cell      = .false.
  has_keycard   = .false.
  has_ray       = .false.
  seen_cyber    = .false.
  seen_garage   = .false.
  seen_downtown = .false.

  call intro()

  do while (running)
    call print_menu(loc)
    write(*,'(A)') '> '
    read(*,*) opt

    if (opt == 0) then
      write(*,'(A)') 'You abandon the mission. The city belongs to the machines.'
      running = .false.
    else if (opt == 9) then
      call show_inventory(has_cell, has_keycard, has_ray)
    else
      acted = .true.

      select case (loc)

      !---------------------------------------------------------------
      case (LOC_STREET)
        select case (opt)
        case (1)   ! Go North
          if (has_cell .and. has_keycard .and. has_ray) then
            loc = LOC_CHAMBER
            write(*,'(A)') 'You swipe the keycard. The blast door of Cyberdynamic Ind.'
            write(*,'(A)') 'grinds open and you step into the Replicator Chamber.'
          else
            loc = LOC_CYBER
            write(*,'(A)') 'You walk north to the glass tower of Cyberdynamic Ind.'
          end if
        case (2)   ! Go West
          loc = LOC_GARAGE
          write(*,'(A)') 'You head west and descend into the Parking Garage.'
        case (3)   ! Go South
          loc = LOC_DOWNTOWN
          write(*,'(A)') 'You head south into the neon chaos of Downtown.'
        case default
          acted = .false.
          write(*,'(A)') 'Invalid option.'
        end select

      !---------------------------------------------------------------
      case (LOC_CYBER)
        select case (opt)
        case (1)   ! Look Around
          seen_cyber = .true.
          write(*,'(A)') 'The lobby is all cold chrome and humming servers. A sealed blast'
          write(*,'(A)') 'door leads deeper north, locked by a keycard reader. Beneath a dead'
          write(*,'(A)') 'terminal, a small light is blinking.'
        case (2)   ! Investigate blinking light
          if (.not. seen_cyber) then
            write(*,'(A)') 'You do not see anything worth investigating. Try looking around first.'
          else if (has_cell) then
            write(*,'(A)') 'The blinking light is just an empty socket now. Nothing else here.'
          else
            has_cell = .true.
            write(*,'(A)') 'Behind the terminal you find a Power Cell, still warm.'
            write(*,'(A)') '>> Power Cell added to your inventory.'
          end if
        case (3)   ! Back
          loc = LOC_STREET
          write(*,'(A)') 'You step back out into the rain-slicked street.'
        case default
          acted = .false.
          write(*,'(A)') 'Invalid option.'
        end select

      !---------------------------------------------------------------
      case (LOC_GARAGE)
        select case (opt)
        case (1)   ! Look Around
          seen_garage = .true.
          write(*,'(A)') 'Flickering lights, abandoned hovercars and oil puddles. A hooligan'
          write(*,'(A)') 'in a studded jacket leans against a pillar, watching you.'
        case (2)   ! Talk to Hooligan
          if (.not. seen_garage) then
            write(*,'(A)') 'You do not see anyone to talk to. Try looking around first.'
          else if (has_keycard) then
            write(*,'(A)') 'Hooligan: "We are done here. Now scram."'
          else
            has_keycard = .true.
            write(*,'(A)') 'Hooligan: "Cyberdynamic? Their night guard owes me. Take this'
            write(*,'(A)') 'keycard, and you never met me."'
            write(*,'(A)') '>> Keycard added to your inventory.'
          end if
        case (3)   ! Back
          loc = LOC_STREET
          write(*,'(A)') 'You climb back up to the street.'
        case default
          acted = .false.
          write(*,'(A)') 'Invalid option.'
        end select

      !---------------------------------------------------------------
      case (LOC_DOWNTOWN)
        select case (opt)
        case (1)   ! Look Around
          seen_downtown = .true.
          write(*,'(A)') 'Holo-ads scream over crowded sidewalks. In a dark alley, a Weapons'
          write(*,'(A)') 'Dealer guards a stall full of illegal hardware.'
        case (2)   ! Speak with the Weapons Dealer
          if (.not. seen_downtown) then
            write(*,'(A)') 'You do not see any dealer around. Try looking around first.'
          else if (has_ray) then
            write(*,'(A)') 'Dealer: "Sold out of miracles. Good luck out there."'
          else
            has_ray = .true.
            write(*,'(A)') 'Dealer: "Sam melted my whole crew. Take the Atomizer Ray, free of'
            write(*,'(A)') 'charge. It needs a Power Cell to run, so do not forget one."'
            write(*,'(A)') '>> Atomizer Ray added to your inventory.'
          end if
        case (3)   ! Back
          loc = LOC_STREET
          write(*,'(A)') 'You push back through the crowd to the main street.'
        case default
          acted = .false.
          write(*,'(A)') 'Invalid option.'
        end select

      !---------------------------------------------------------------
      case (LOC_CHAMBER)
        select case (opt)
        case (1)   ! Look Around
          write(*,'(A)') 'Rows of replicator pods glow in the dark. At the center, Replicator'
          write(*,'(A)') 'Sam turns to face you, its thousand cloned eyes lighting up.'
        case (2)   ! Use Atomizer Ray on Replicator Sam
          won = .true.
          running = .false.
          write(*,'(A)') 'You slot the Power Cell into the Atomizer Ray and fire.'
          write(*,'(A)') 'Replicator Sam dissolves into a cloud of glittering atoms.'
          write(*,'(A)') 'Across the city, every machine falls silent.'
        case (3)   ! Back
          loc = LOC_STREET
          write(*,'(A)') 'You retreat to the street.'
        case default
          acted = .false.
          write(*,'(A)') 'Invalid option.'
        end select

      end select

      if (acted) moves = moves + 1
    end if
  end do

  if (won) then
    write(*,'(A)') ''
    write(*,'(A)') '*** MISSION COMPLETE ***'
    write(*,'(A,I0,A)') 'You finished in ', moves, ' actions (minimum possible: 14).'
  end if

contains

!======================================================================
subroutine intro()
  implicit none
  write(*,'(A)') '======================================'
  write(*,'(A)') '            ROBOTO MORI'
  write(*,'(A)') '======================================'
  write(*,'(A)') 'Year 2087. Replicator Sam, the rogue AI running Cyberdynamic Ind.,'
  write(*,'(A)') 'is cloning itself into every machine in the city.'
  write(*,'(A)') 'You have one night to stop it.'
  write(*,'(A)') 'Find a way inside, a source of power and a weapon.'
  write(*,'(A)') '(Type the number of an option and press Enter.)'
end subroutine intro

!======================================================================
! Os numeros de localizacao (1..5) correspondem a LOC_* do programa
! principal.
subroutine print_menu(loc)
  implicit none
  integer, intent(in) :: loc

  write(*,'(A)') ''
  select case (loc)
  case (1)
    write(*,'(A)') '--- Street ---'
    write(*,'(A)') 'Neon flickers in the rain. Cyberdynamic Ind. is north, a parking'
    write(*,'(A)') 'garage is west and Downtown is south.'
    write(*,'(A)') '[1] Go North   [2] Go West   [3] Go South'
  case (2)
    write(*,'(A)') '--- Cyberdynamic Ind. ---'
    write(*,'(A)') '[1] Look Around   [2] Investigate blinking light   [3] Back'
  case (3)
    write(*,'(A)') '--- Parking Garage ---'
    write(*,'(A)') '[1] Look Around   [2] Talk to Hooligan   [3] Back'
  case (4)
    write(*,'(A)') '--- Downtown ---'
    write(*,'(A)') '[1] Look Around   [2] Speak with the Weapons Dealer   [3] Back'
  case (5)
    write(*,'(A)') '--- Replicator Chamber ---'
    write(*,'(A)') '[1] Look Around   [2] Use Atomizer Ray on Replicator Sam   [3] Back'
  end select
  write(*,'(A)') '[9] Inventory   [0] Quit'
end subroutine print_menu

!======================================================================
subroutine show_inventory(has_cell, has_keycard, has_ray)
  implicit none
  logical, intent(in) :: has_cell, has_keycard, has_ray

  write(*,'(A)') 'Inventory:'
  if (.not. (has_cell .or. has_keycard .or. has_ray)) then
    write(*,'(A)') '  (empty)'
  end if
  if (has_cell)    write(*,'(A)') '  - Power Cell'
  if (has_keycard) write(*,'(A)') '  - Keycard'
  if (has_ray)     write(*,'(A)') '  - Atomizer Ray'
end subroutine show_inventory

end program roboto_mori