#include <stdio.h>

int main()
{
    int age, licence;
    printf("Enter your Age : \n");
    scanf("%d", &age);
    printf("you have a licence (yes=1,no=0) :\n");
    scanf("%d", &licence);
    if (age >= 18 && licence == 1)
    {
        printf("yes eligbial\n");
    }
    else
    {
        printf("not eligbial\n");
    }

    return 0;
}