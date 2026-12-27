#include <stdio.h>

int main()
{
    int hindi = 60;
    int english = 30;
    int math = 79;
    if (hindi <= 100 && hindi >= 40)
    {
        printf(" hindi pass \n");
    }
    else
        printf("hindi fall\n");
    if (english <= 100 && english >= 40)
    {
        printf(" english pass \n");
    }
    else
        printf("english fall\n");
    if (math <= 100 && math >= 40)
    {
        printf(" math pass \n");
    }
    else
        printf("math fall\n");

    return 0;
}